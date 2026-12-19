"""What a document says, without its design: text, CSV, Word, Excel, PowerPoint, OpenDocument and the list inside a ZIP. Standard library
only, reads only. Nothing in a document is ever run: no macros, no links followed, no external entities."""
from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from xml.etree import ElementTree as ET

TEXT = {".txt", ".log", ".md", ".json", ".xml", ".html", ".htm", ".srt", ".vtt", ".ini", ".yml", ".yaml", ".vcf", ".ics", ".rtf", ".gpx", ".kml", ".nfo", ".eml"}
TABLE = {".csv", ".tsv"}
OFFICE = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".odt", ".ods", ".odp"}
PACK = {".zip", ".apk", ".jar", ".cbz", ".epub"}
OLD = {".doc", ".xls", ".ppt"}                       # binary: only if inside they are really text or HTML
SHOWN = TEXT | TABLE | OFFICE | PACK | OLD
MAX_TEXT, MAX_PART, MAX_ROWS, MAX_COLS = 200_000, 40 << 20, 300, 40


class Odd(Exception):
    """Cannot be shown; the text says why, for the person."""


def _decode(b: bytes) -> str:
    for enc in ("utf-8-sig",) if not b.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-16",):
        try:
            return b.decode(enc)
        except UnicodeDecodeError as e:
            if e.start > len(b) - 5:                  # cut in the middle of a letter
                return b[:e.start].decode(enc, "replace")
    return b.decode("cp1252", "replace")


def _part(z: zipfile.ZipFile, name: str) -> bytes:
    with z.open(name) as f:
        b = f.read(MAX_PART + 1)
    if len(b) > MAX_PART:
        raise Odd("es demasiado grande para la vista previa")
    return b


def _xml(z: zipfile.ZipFile, name: str) -> ET.Element:
    b = _part(z, name)
    if b"<!DOCTYPE" in b[:4000] or b"<!ENTITY" in b:
        raise Odd("lleva dentro definiciones raras y no se abre por seguridad")
    return ET.fromstring(b)


def _tag(e: ET.Element) -> str:
    return e.tag.rsplit("}", 1)[-1]


def _number(name: str) -> int:
    m = re.search(r"(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def _word(z) -> str:
    out = []
    for p in _xml(z, "word/document.xml").iter():
        if _tag(p) == "p":
            out.append("".join(t.text or "" if _tag(t) == "t" else "\t" if _tag(t) == "tab" else "\n" if _tag(t) in ("br", "cr") else "" for t in p.iter()))
    return "\n".join(out)


def _slides(z) -> str:
    names = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=_number)
    out = []
    for n, name in enumerate(names[:200], 1):
        lines = ["".join(t.text or "" for t in p.iter() if _tag(t) == "t") for p in _xml(z, name).iter() if _tag(p) == "p"]
        out.append(f"— Diapositiva {n} —\n" + "\n".join(x for x in lines if x.strip()))
    return "\n\n".join(out)


def _column(ref: str) -> int:
    n = 0
    for c in re.match(r"[A-Z]*", ref).group():
        n = n * 26 + ord(c) - 64
    return n - 1


def _sheet(z) -> tuple[str, list[list[str]]]:
    names = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=_number)
    if not names:
        raise Odd("no tiene hojas que enseñar")
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in s.iter() if _tag(t) == "t") for s in _xml(z, "xl/sharedStrings.xml") if _tag(s) == "si"]
    rows = []
    for r in _xml(z, names[0]).iter():
        if _tag(r) != "row":
            continue
        row: list[str] = []
        for c in r:
            at = _column(c.get("r", "")) if c.get("r") else len(row)
            if not 0 <= at < MAX_COLS:
                continue
            v = next((x.text or "" for x in c if _tag(x) == "v"), "")
            if c.get("t") == "s" and v.isdigit() and int(v) < len(shared):
                v = shared[int(v)]
            elif c.get("t") == "inlineStr":
                v = "".join(x.text or "" for x in c.iter() if _tag(x) == "t")
            row += [""] * (at - len(row) + 1)
            row[at] = v
        rows.append(row)
        if len(rows) >= MAX_ROWS:
            break
    return (f"Primera hoja de {len(names)}" if len(names) > 1 else ""), rows


def _open_sheet(root) -> list[list[str]]:
    rows = []
    for r in root.iter():
        if _tag(r) == "table-row":
            row = []
            for c in r:
                if _tag(c) == "table-cell":
                    again = next((int(v) for k, v in c.attrib.items() if k.endswith("number-columns-repeated") and v.isdigit()), 1)
                    row += [" ".join("".join(p.itertext()) for p in c if _tag(p) == "p")] * min(again, MAX_COLS)
            rows.append(row[:MAX_COLS])
            if len(rows) >= MAX_ROWS:
                break
    while rows and not any(rows[-1]):
        rows.pop()
    return rows


def read(path: str) -> dict:
    """{"tipo": "texto"|"tabla"|"no", "nota", "texto" | "filas"}."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in OFFICE or ext in PACK:
            with zipfile.ZipFile(path) as z:
                if ext in (".docx", ".docm"):
                    t = _word(z)
                elif ext == ".pptx":
                    t = _slides(z)
                elif ext in (".xlsx", ".xlsm"):
                    note, rows = _sheet(z)
                    return {"tipo": "tabla", "nota": note + (f" · solo las primeras {MAX_ROWS} filas" if len(rows) >= MAX_ROWS else ""), "filas": rows}
                elif ext == ".ods":
                    return {"tipo": "tabla", "nota": "", "filas": _open_sheet(_xml(z, "content.xml"))}
                elif ext in (".odt", ".odp"):
                    t = "\n".join("".join(p.itertext()) for p in _xml(z, "content.xml").iter() if _tag(p) in ("p", "h"))
                else:
                    files = [i for i in z.infolist() if not i.is_dir()]
                    rows = [["Dentro lleva", "Bytes"]] + [[i.filename, f"{i.file_size:,}".replace(",", ".")] for i in files[:MAX_ROWS]]
                    return {"tipo": "tabla", "nota": f"{len(files)} ficheros dentro" + (f" · se ven {MAX_ROWS}" if len(files) > MAX_ROWS else ""), "filas": rows}
            return {"tipo": "texto", "nota": "Solo el texto, sin el diseño" + (" · recortado" if len(t) > MAX_TEXT else ""), "texto": t[:MAX_TEXT] or "(no tiene texto)"}
        with open(path, "rb") as f:
            b = f.read(MAX_TEXT + 1)
        if ext in OLD and (b"\0" in b[:2000] or not b):
            raise Odd("es del formato antiguo de Office: ábrelo desde su carpeta")
        t = _decode(b[:MAX_TEXT])
        cut = " · recortado" if len(b) > MAX_TEXT else ""
        if ext in TABLE:
            try:
                d = csv.Sniffer().sniff(t[:5000], ";,\t|")
            except csv.Error:
                d = csv.excel
                d.delimiter = ";" if t[:2000].count(";") > t[:2000].count(",") else ","
            rows = [r[:MAX_COLS] for _, r in zip(range(MAX_ROWS), csv.reader(io.StringIO(t), d))]
            return {"tipo": "tabla", "nota": f"Las primeras {MAX_ROWS} filas" if len(rows) >= MAX_ROWS else "", "filas": rows}
        if ext == ".rtf":
            t = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info|\*)[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", t))
            t = re.sub(r"\\[a-z]+-?\d* ?|[{}]", "", re.sub(r"\\par[d]?\b ?", "\n", t)).strip()
        return {"tipo": "texto", "nota": cut.strip(" ·").capitalize(), "texto": t or "(está vacío)"}
    except Odd as e:
        return {"tipo": "no", "nota": f"No se puede enseñar: {e}."}
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError, NotImplementedError, csv.Error, ValueError):
        return {"tipo": "no", "nota": "No se puede enseñar: está dañado, tiene contraseña o no es lo que dice su nombre."}
