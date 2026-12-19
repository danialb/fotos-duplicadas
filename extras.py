"""More things worth knowing about a folder: ZIPs already unpacked, delicate files, versions of one document, what one folder adds to
another. READ ONLY: nothing here writes, and ZIPs are only listed, never unpacked."""
from __future__ import annotations

import difflib
import os
import re
import struct
import zipfile
import zlib
from collections import Counter, defaultdict

import documentos
from memoria import plain

SURE = ("identicas", "misma", "videos", "audios")              # groups that are the same thing, not just look-alikes


# ---- ZIPs whose content is already loose somewhere ---------------------------------------------------------------------

def crc(path: str) -> int:
    c = 0
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            c = zlib.crc32(b, c)
    return c


def unpacked(files: list[dict], pool, known: dict | None = None, learnt=lambda rows: None, progress=lambda n, of: None) -> list[dict]:
    """For each ZIP, how much of it is also outside: same size and same CRC, whatever the name."""
    inside = {}
    for i, f in enumerate(files):
        if f["x"] == ".zip" and f["s"] and not f["cloud"]:
            try:
                with zipfile.ZipFile(f["p"]) as z:
                    m = [(x.filename, x.file_size, x.CRC) for x in z.infolist()[:50_000] if not x.is_dir() and x.file_size]
                    if m and not any(x.flag_bits & 1 for x in z.infolist()):              # with a password the CRC may be missing
                        inside[i] = m
            except (OSError, zipfile.BadZipFile, ValueError, NotImplementedError):
                continue
    sizes, known = {s for m in inside.values() for _, s, _ in m}, dict(known or {})

    def one(i):
        try:
            return i, crc(files[i]["p"])
        except OSError:
            return i, None
    loose = defaultdict(list)
    ids = [i for i, f in enumerate(files) if f["s"] in sizes and i not in inside and not f["cloud"]]
    ask = [i for i in ids if i not in known]
    for at in range(0, len(ask), 2000):
        got = [(i, c) for i, c in pool.map(one, ask[at:at + 2000]) if c is not None]
        known.update((i, (c,)) for i, c in got)
        learnt(got)
        progress(min(at + 2000, len(ask)), len(ask))
    for i in ids:
        if i in known:
            loose[files[i]["s"], known[i][0]].append(i)
    out = []
    for i, m in inside.items():
        found = [loose[s, c] for _, s, c in m if (s, c) in loose]
        if len(found) == len(m) or (len(found) >= 2 and len(found) * 2 >= len(m)):
            dirs = Counter(files[j]["d"] for g in found for j in {files[j]["d"]: j for j in g}.values())
            out.append({"i": i, "n": len(m), "fuera": len(found), "donde": dirs.most_common(1)[0][0], "faltan": [n for n, s, c in m if (s, c) not in loose][:200]})
    return sorted(out, key=lambda x: (x["fuera"] < x["n"], -files[x["i"]]["s"]))


# ---- delicate files, by name and type only -----------------------------------------------------------------------------

_W = lambda words: re.compile(rf"(?<![a-z])(?:{words})(?![a-z])")                                   # noqa: E731
DELICATE = [("certificado o clave digital", None, {".p12", ".pfx", ".pem", ".key", ".ppk", ".jks", ".keystore", ".kdbx", ".kdb", ".asc", ".gpg", ".ovpn", ".wallet"}),
            ("copia de chats de WhatsApp", re.compile(r"^(?:msgstore|wa|backup|chatsettingsbackup).*\.crypt\d*$|^chat de whatsapp con|^whatsapp chat"), set()),
            ("contraseñas o códigos de acceso", _W(r"contrasenas?|passwords?|claves?|codigos? de (?:recuperacion|respaldo|seguridad)|recovery[ _-]codes?|backup[ _-]codes?|(?:seed|frase)[ _-](?:phrase|semilla)|wifi pass"), set()),
            ("documento de identidad", _W(r"dni|nie|nif|pasaportes?|passports?|carnet(?: de conducir)?|permiso de conducir|libro de familia|empadronamiento|id card"), set()),
            ("dinero o trabajo", _W(r"nominas?|iban|extractos?(?: bancarios?)?|tarjetas? de (?:credito|debito)|declaracion de la renta|renta 20\d\d|vida laboral|hipoteca|escrituras?"), set()),
            ("salud", _W(r"tarjeta sanitaria|informes? medicos?|analitica|historial? clinic[oa]|receta medica"), set()),
            ("agenda o correo", None, {".vcf", ".pst", ".ost", ".mbox"})]

HINT = re.compile(r"crypt|whatsapp|contrasen|passw|clave|codigo|code|seed|frase|wifi|dni|nie|nif|pasaport|passport|carnet|conduc|familia|empadron|card|nomina|iban|extracto|tarjeta|renta|vida|hipoteca|escritura|medic|analitica|clinic")


def delicate(files: list[dict]) -> list[tuple[int, str]]:
    """(number, why). Looks only at the name, never inside."""
    out, types = [], set().union(*(e for _, _, e in DELICATE))
    for i, f in enumerate(files):
        name = f["n"].lower() if f["n"].isascii() else plain(f["n"])
        if f["x"] not in types and not HINT.search(name):                      # nearly all the names end here
            continue
        words = re.sub(r"[_.+-]+", " ", name)
        for why, rx, ext in DELICATE:
            if f["x"] in ext or (rx and (rx.search(name) or rx.search(words))):
                out.append((i, why))
                break
    return out


# ---- versions of one document ------------------------------------------------------------------------------------------

FAMILY = {**dict.fromkeys((".doc", ".docx", ".docm", ".odt", ".rtf", ".txt", ".pdf"), "texto"), **dict.fromkeys((".xls", ".xlsx", ".xlsm", ".ods", ".csv"), "hoja"),
          **dict.fromkeys((".ppt", ".pptx", ".odp"), "diapositivas")}
MARK = re.compile(r"\(\d+\)|\b(?:copia|copy)(?: (?:de|of))?\b(?: \d+\b)?|\bv(?:er|ersion)? ?\d+(?: \d+)?\b|\b(?:final|definitiv[oa]|ultim[oa]|nuev[oa]|viej[oa]|antigu[oa]|borrador|draft|revisad[oa]|corregid[oa]|modificad[oa]|firmad[oa]|buen[oa])\b")


def stem(name: str) -> tuple[str, bool]:
    """(the name without «v2», «final», «(1)»…, whether it had any of those)."""
    s = re.sub(r"[\s_.-]+", " ", plain(os.path.splitext(name)[0])).strip()
    k = re.sub(r"\s+", " ", MARK.sub(" ", s)).strip()
    return k, k != s


def lines(path: str) -> list[str]:
    d = documentos.read(path)
    return d["texto"].splitlines() if d["tipo"] == "texto" else [" | ".join(r) for r in d["filas"]] if d["tipo"] == "tabla" else []


def versions(files: list[dict], twins: dict[int, int], pool) -> list[dict]:
    """Documents that look like versions of the same one: by their name, or because most of the text is the same."""
    docs = [i for i, f in enumerate(files) if f["x"] in FAMILY and f["s"] and not f["cloud"] and i not in twins]
    up = {i: i for i in docs}
    why = {}

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    by = defaultdict(list)
    for i in docs:
        k, mark = stem(files[i]["n"])
        if len(re.sub(r"[^a-z]", "", k)) >= 4:
            by[k, FAMILY[files[i]["x"]]].append((i, mark))
    for g in by.values():
        if 1 < len(g) <= 40 and any(m for _, m in g):
            for i, _ in g[1:]:
                up[top(i)] = top(g[0][0])
            why[g[0][0]] = "nombre"

    def words(i):
        try:
            w = plain(" ".join(lines(files[i]["p"]))).split()
        except Exception:                                                # noqa: BLE001 - a damaged document has no text
            w = []
        return i, {hash(" ".join(w[n:n + 4])) for n in range(len(w) - 3)} if len(w) >= 30 else set()
    ready = [i for i in docs if files[i]["x"] in documentos.SHOWN and files[i]["s"] < 3 << 20][:600]
    sets = sorted(((i, s) for i, s in pool.map(words, ready) if s), key=lambda x: len(x[1]))
    for n, (i, a) in enumerate(sets):
        for j, b in sets[n + 1:]:
            if len(b) * .6 > len(a):
                break
            if FAMILY[files[i]["x"]] == FAMILY[files[j]["x"]] and top(i) != top(j) and len(a & b) >= .6 * len(a | b):
                up[top(j)] = top(i)
                why.setdefault(i, "texto")
    out = defaultdict(list)
    for i in docs:
        out[top(i)].append(i)
    named = {top(i) for i, w in why.items() if w == "nombre"}
    return [{"f": sorted(g, key=lambda i: -files[i]["m"]), "por": "nombre" if t in named else "texto"} for t, g in out.items() if len(g) > 1]


def changes(a: str, b: str, limit: int = 3000) -> list[list[str]]:
    """What b has and a has not, line by line: [" ", "+" or "-", text]. Long stretches without changes are cut."""
    x, y, out = lines(a), lines(b), []
    if not x or not y:
        return out
    for tag, i, j, p, q in difflib.SequenceMatcher(None, x, y, autojunk=len(x) + len(y) > 4000).get_opcodes():
        if tag == "equal":
            same = x[i:j]
            out += [[" ", t] for t in (same if len(same) <= 6 else [*same[:2], f"… {len(same) - 4} líneas iguales …", *same[-2:]])]
        else:
            out += [["-", t] for t in x[i:j]] + [["+", t] for t in y[p:q]]
    return out[:limit]


# ---- damaged files -----------------------------------------------------------------------------------------------------

PACKED = {".zip", ".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".odt", ".ods", ".odp", ".epub", ".apk", ".jar"}
MP4 = {".mp4", ".mov", ".m4v", ".3gp"}


def damage(path: str, ext: str, size: int) -> str:
    """Why it looks damaged, or "". Quick looks only: both ends and the inner index, never the whole file."""
    with open(path, "rb") as f:
        head = f.read(4096)
        f.seek(max(0, size - 4096))
        tail = f.read(4096)
        if size >= 64 and not any(head) and not any(tail):
            return "está lleno de ceros: se perdió lo que tenía"
        if ext == ".pdf" and b"%PDF" in head[:1024] and b"%%EOF" not in tail:
            return "puede que le falte el final"
        if ext in MP4 and head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"):
            pos, seen = 0, set()
            while pos + 8 <= size:
                f.seek(pos)
                n, name = struct.unpack(">I4s", f.read(8))
                if n == 1:
                    n = struct.unpack(">Q", f.read(8))[0]
                seen.add(name)
                if n == 0:
                    break
                if n < 8:
                    break
                if pos + n > size:
                    return "le falta el final"
                pos += n
            if b"moov" not in seen:
                return "le falta el índice: no se puede reproducir"
    if ext in PACKED and head[:2] == b"PK":
        try:
            zipfile.ZipFile(path).close()
        except (zipfile.BadZipFile, ValueError, NotImplementedError, EOFError):
            return "le falta el final o está roto por dentro"
    return ""


# ---- shortcuts that lead nowhere ---------------------------------------------------------------------------------------

def target(path: str) -> str | None:
    """Where a .lnk points to, when it is a file or folder of this PC."""
    with open(path, "rb") as f:
        b = f.read(1 << 16)
    try:
        if b[:4] != b"L\0\0\0":
            return None
        flags, pos = struct.unpack_from("<I", b, 20)[0], 76
        if flags & 1:
            pos += 2 + struct.unpack_from("<H", b, pos)[0]
        if not flags & 2 or not struct.unpack_from("<I", b, pos + 8)[0] & 1:
            return None
        head = struct.unpack_from("<I", b, pos + 4)[0]
        if head >= 0x24:
            text = lambda o: b[pos + o:].decode("utf-16-le", "ignore").split("\0")[0]              # noqa: E731
            return text(struct.unpack_from("<I", b, pos + 28)[0]) + text(struct.unpack_from("<I", b, pos + 32)[0])
        text = lambda o: b[pos + o:].split(b"\0")[0].decode("mbcs" if os.name == "nt" else "cp1252", "replace")      # noqa: E731
        return text(struct.unpack_from("<I", b, pos + 16)[0]) + text(struct.unpack_from("<I", b, pos + 24)[0])
    except struct.error:
        return None


def broken_links(files: list[dict]) -> list[tuple[int, str]]:
    out = []
    for i, f in enumerate(files):
        if f["x"] == ".lnk" and f["s"] and not f["cloud"]:
            try:
                t = target(f["p"])
            except OSError:
                continue
            if t and t[1:3] == ":\\" and os.path.exists(t[:3]) and not os.path.exists(t):              # a drive that is not plugged in proves nothing
                out.append((i, t))
    return out


# ---- program projects: there, a repeated file is usually needed in both places -----------------------------------------

MARKERS = {"package.json", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "cmakelists.txt", "cargo.toml", "go.mod", "composer.json", "requirements.txt", "setup.py",
           "pyproject.toml", "makefile", "gemfile", "manage.py", "pyvenv.cfg", "docker-compose.yml", "dockerfile", "androidmanifest.xml", "tsconfig.json", "pubspec.yaml", "angular.json"}
CODE = {".js", ".ts", ".tsx", ".jsx", ".py", ".java", ".class", ".c", ".h", ".cpp", ".hpp", ".cs", ".php", ".go", ".rs", ".rb", ".css", ".scss", ".vue", ".kt", ".swift", ".sh", ".sql", ".map", ".pyc", ".pyd", ".dll", ".lib", ".jar"}


def projects(files: list[dict], folders: list[str], skipped: list[str], every: bool = False) -> list[int]:
    """Numbers of the folders where a project starts (`every`: also the ones inside another). One that holds camera pictures is not taken as such: its inner ones may be."""
    num = {d: n for n, d in enumerate(folders)}
    up = [num.get(os.path.dirname(d), -1) for d in folders]
    sign, code, camera = set(), [0] * len(folders), [0] * len(folders)
    for f in files:
        n = num[f["d"]]
        if f["n"].lower() in MARKERS or f["x"] in (".sln", ".csproj", ".vcxproj"):
            sign.add(n)
        code[n] += f["x"] in CODE
        camera[n] += bool(f.get("cam")) or (f["k"] in ("imagen", "vídeo") and bool(re.match(r"(?:IMG|VID|DSC|PXL|\d{8})[-_]?\d", f["n"], re.I)))
    for d in skipped:
        if os.path.basename(d).lower() in (".git", "node_modules", ".venv") and os.path.dirname(d) in num:
            sign.add(num[os.path.dirname(d)])
    for n in sorted(range(len(folders)), key=lambda n: -folders[n].count(os.sep)):
        if up[n] >= 0:
            code[up[n]] += code[n]
            camera[up[n]] += camera[n]
    out: set[int] = set()
    for n in sorted(sign, key=lambda n: (folders[n].count(os.sep), n)):
        d = up[n]
        while d >= 0 and d not in out and not every:
            d = up[d]
        if (d < 0 or every) and up[n] >= 0 and camera[n] <= 20 and camera[n] * 4 <= code[n] + 8:      # inside another one it is already counted
            out.add(n)
    return sorted(out)


# ---- what one folder adds to another -----------------------------------------------------------------------------------

def missing(data: dict, a: int, b: int) -> list[int]:
    """Files below folder a that are not below folder b (or anywhere else, b = -1), neither identical nor as the same picture, video or audio."""
    F, up = data["f"], list(range(len(data["f"])))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    def below(root):
        ok = [False] * len(data["carpetas"])
        for n in range(len(ok)):
            d = n
            while d >= 0 and d != root:
                d = data["padre"][d]
            ok[n] = d == root
        return ok
    for g in data["grupos"]:
        if g["c"] in SURE:
            for i in g["f"][1:]:
                up[top(i)] = top(g["f"][0])
    A, B = below(a), below(b) if b >= 0 else [True] * len(data["carpetas"])
    if b >= 0 and A[b]:                                                  # the copy is inside: what is in it is not «new»
        A = [x and not y for x, y in zip(A, B)]
    have = {top(i) for i, f in enumerate(F) if B[f[0]] and not A[f[0]]}
    return [i for i, f in enumerate(F) if A[f[0]] and f[2] and top(i) not in have]
