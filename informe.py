"""The result as one page to keep, send or print, and as a PDF when Edge or Chrome is there. Saved in informes/, next to the program,
never in the folders that were analysed. No pictures inside: only names and figures."""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
from html import escape as esc
from pathlib import Path

NAMES = {"identicas": "Ficheros idénticos", "misma": "Misma foto, otro fichero", "videos": "Mismo vídeo, otro fichero", "audios": "Mismo audio, otro fichero",
         "parecidas": "Fotos parecidas (ráfagas)", "capturas": "Capturas parecidas"}
CSS = """body{font:15px/1.5 "Segoe UI",sans-serif;color:#191919;max-width:1000px;margin:32px auto;padding:0 20px}h1{font-size:26px;margin:0}h2{font-size:19px;margin:30px 0 8px;break-after:avoid}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;padding:5px 10px 5px 0;border-bottom:1px solid #dcdcd8;vertical-align:top;overflow-wrap:anywhere}th{font-weight:600}.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.s{color:#5f6368}.t{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}.t div{border:1px solid #dcdcd8;border-radius:10px;padding:10px 16px;flex:1 1 150px}.t b{display:block;font-size:24px}.m{background:#e6e6e2;height:12px;border-radius:3px}.m i{display:block;height:12px;background:#257de0;border-radius:3px;min-width:2px}
tr{break-inside:avoid}@page{margin:14mm}@media print{body{margin:0;max-width:none;padding:0}.m,.m i{print-color-adjust:exact;-webkit-print-color-adjust:exact}}"""


def page(data: dict, top: int = 40) -> str:
    from repetidas import human
    F, C, G = data["f"], data["carpetas"], data["grupos"]
    path = lambda i: os.path.join(C[F[i][0]], F[i][1])                                          # noqa: E731
    out = []

    def table(title, head, rows, note=""):
        if rows:
            th = "".join(f'<th class="{"n" if h.startswith("#") else ""}">{esc(h.lstrip("#"))}</th>' for h in head)
            tr = "".join("<tr>" + "".join(f'<td class="{"n" if h.startswith("#") else ""}">{c if c.startswith("<div class") else esc(c)}</td>' for h, c in zip(head, r)) + "</tr>" for r in rows)
            out.append(f"<h2>{esc(title)}</h2>" + (f'<p class="s">{esc(note)}</p>' if note else "") + f"<table><tr>{th}</tr>{tr}</table>")
    meter = lambda v, mx: f'<div class="m"><i style="width:{v * 100 / max(1, mx):.1f}%"></i></div>'    # noqa: E731
    total = sum(f[2] for f in F)
    sure = [g for g in G if g["c"] in ("identicas", "misma", "videos", "audios")]
    tiles = [("Ocupan", human(total)), ("Ficheros", f"{len(F):n}"), ("Copias idénticas", human(sum(g["b"] for g in G if g["c"] == "identicas"))), ("Repetido en total", human(sum(g["b"] for g in sure)))]
    out.append('<div class="t">' + "".join(f'<div><span class="s">{esc(a)}</span><b>{esc(b)}</b></div>' for a, b in tiles) + "</div>")
    table("Repetidos", ["Qué", "#Grupos", "#Sobran", "#Ocupan"], [[n, str(len(g)), str(sum(len(x["f"]) - 1 for x in g)), human(sum(x["b"] for x in g))] for c, n in NAMES.items() for g in [[x for x in G if x["c"] == c]] if g],
          "Las parecidas no son copias: hay que mirarlas una a una.")
    kinds: dict[str, list] = {}
    for f in F:
        k = kinds.setdefault(f[4], [0, 0])
        k[0] += 1
        k[1] += f[2]
    table("Qué ocupa el espacio", ["Tipo", "#Ficheros", "#Ocupan", "Parte"], [[k, str(n), human(s), meter(s, total)] for k, (n, s) in sorted(kinds.items(), key=lambda x: -x[1][1])])
    if data.get("nuevo"):
        ids = sorted(data["nuevo"], key=lambda i: -F[i][2])
        table(f"Lo que no está en la copia ({len(ids)})", ["Fichero", "#Ocupa"], [[path(i), human(F[i][2])] for i in ids[:300]], "" if len(ids) <= 300 else "Los 300 que más ocupan.")
    table("Lo repetido que más ocupa", ["Quedarse", "Repetidos", "#Sobran"], [[path(g["f"][0]), "\n".join(path(i) for i in g["f"][1:6]) + (f"\ny {len(g['f']) - 6} más" if len(g["f"]) > 6 else ""), human(g["b"])] for g in sure[:top]],
          f"Los {top} primeros de {len(sure)}." if len(sure) > top else "")
    table("Carpetas que se repiten", ["Carpeta", "Está en", "#Cuánto"], [[x["a"], x["b"], f"{x['pa']} %"] if x["pa"] >= x["pb"] else [x["b"], x["a"], f"{x['pb']} %"] for x in data["iguales"] if x["n"] >= 3 and max(x["pa"], x["pb"]) >= 50][:top])
    size = [0] * len(C)
    for f in F:
        size[f[0]] += f[2]
    big = sorted((n for n in range(len(C)) if size[n]), key=lambda n: -size[n])[:15]
    table("Carpetas que más pesan", ["Carpeta", "#Ocupa", "Parte"], [[C[n], human(size[n]), meter(size[n], size[big[0]])] for n in big], "Sin contar sus subcarpetas.")
    table("Ficheros más grandes", ["Fichero", "#Ocupa"], [[path(i), human(F[i][2])] for i in sorted(range(len(F)), key=lambda i: -F[i][2])[:20]])
    table("ZIP que ya están descomprimidos", ["ZIP", "Dentro y fuera", "Dónde"], [[path(z["i"]), f"{z['fuera']} de {z['n']}", z["donde"]] for z in data.get("zips", [])])
    table("En otros discos", ["Disco", "#Ya están allí", "Visto el"], [[d["nombre"], f"{len(d['hay'])} de {sum(1 for f in F if f[2])}", d["fecha"]] for d in data.get("discos", [])])
    table("Para revisar", ["Qué", "#Cuántos"], [[t, str(len(data[k]))] for k, t in (("rotas", "Fotos que no se abren"), ("extension", "Con la extensión cambiada"), ("delicados", "Con datos delicados, por su nombre"), ("vacias", "Carpetas vacías"), ("temporales", "Temporales"), ("nube", "Solo en la nube")) if data.get(k)])
    body = "".join(out).replace("\n", "<br>")
    return (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Fotos repetidas · {esc(data["fecha"])}</title><style>{CSS}</style></head><body><h1>Fotos repetidas</h1>'
            f'<p class="s">{"<br>".join(esc(r) for r in data["raices"])}<br>Mirado el {esc(data["fecha"])}. No se ha borrado ni cambiado nada.</p>{body}</body></html>')


def browser() -> str | None:
    places = [os.path.join(os.environ.get(v, ""), p) for p in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    return next((p for p in places if os.path.isfile(p)), None)


def save(data: dict, folder: Path) -> list[Path]:
    folder.mkdir(exist_ok=True)
    page_at = folder / f"informe-{time.strftime('%Y-%m-%d-%H%M%S')}.html"
    page_at.write_text(page(data), encoding="utf-8")
    out, exe = [page_at], browser()
    if exe:
        pdf = page_at.with_suffix(".pdf")
        with tempfile.TemporaryDirectory(prefix="fotos-informe-", ignore_cleanup_errors=True) as t:                  # its own profile: the person's browser is not touched
            try:
                subprocess.run([exe, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-background-networking", f"--user-data-dir={t}", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", page_at.as_uri()],
                               capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if pdf.exists():
            out.append(pdf)
    return out
