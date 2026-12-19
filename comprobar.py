"""Comprueba una carpeta: enseña el resumen aquí mismo y abre el visor. Nunca borra, mueve ni cambia nada.

Uso:  python comprobar.py CARPETA [otra carpeta …] [opciones]
      python comprobar.py "C:\\Mis fotos"

  --contra COPIA      qué trae de nuevo: lo que no está en COPIA (otra carpeta o un disco recordado)
  --recordar NOMBRE   guarda qué hay, para comparar otro día con el disco desenchufado
  --discos            los discos recordados · --olvidar NOMBRE
  --integridad        lee todo entero y avisa si algo se ha estropeado desde la última vez
  --enviar-a          pone «Buscar repetidas» en el menú Enviar a del Explorador (pregunta antes)
  --arbol             solo el árbol de carpetas con lo que ocupa cada una · --niveles N (por defecto 3)
  --node-modules      solo localiza todos los node_modules, con lo que ocupan; no analiza nada más
  --informe           guarda el resultado en una página y un PDF, en informes\\
  --solo-fotos        solo fotos y vídeos: mucho más rápido en carpetas con de todo
  --saltar NOMBRE     no entra en las carpetas que se llamen así (se puede repetir)
  --solo-texto    solo el resumen: no abre el visor y termina
  --lista N       cuántos enseña de cada cosa (por defecto 15)
  --sin-abrir     deja el visor listo, sin abrir el navegador
  --puerto N      puerto fijo del visor
Sin carpeta, la pregunta."""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = HERE / ".venv" / "Scripts" / "python.exe"
NAMES = (("identicas", "Ficheros idénticos"), ("misma", "Misma foto, otro fichero"), ("videos", "Mismo vídeo, otro fichero"), ("audios", "Mismo audio, otro fichero"),
         ("parecidas", "Fotos parecidas (ráfagas)"), ("capturas", "Capturas parecidas"))


def summary(data: dict, top: int = 15) -> str:
    """The result in plain text: what there is, what is repeated and where the space goes."""
    from repetidas import human
    F, C, G, out = data["f"], data["carpetas"], data["grupos"], []
    roots = data["raices"]

    def short(full):                                                    # with one folder, its own path is not repeated in every line
        if len(roots) > 1:
            return full
        return f"(la propia {Path(full).name})" if full == roots[0] else os.path.relpath(full, roots[0])

    def path(i):
        return short(os.path.join(C[F[i][0]], F[i][1]))

    def part(title, rows, total=None):
        if rows:
            out.extend(["", title + (f"  (los {len(rows)} primeros de {total})" if total and total > len(rows) else ""), *rows])

    out.append(f"{len(F)} ficheros en {len(C)} carpetas · {human(sum(f[2] for f in F))}")
    if data["saltadas"][0]:
        out.append(f"No se ha entrado en {data['saltadas'][0]} carpetas de programas (node_modules, .git…) o que has pedido saltar.")
    if data["antes"]:
        a = data["antes"]
        dn, ds = len(F) - a["n"], sum(f[2] for f in F) - a["s"]
        out.append(f"Desde el {a['fecha']}: " + (f"{dn:+d} ficheros, {'+' if ds >= 0 else '-'}{human(abs(ds))}" if dn or ds else "igual"))
    out += ["", f"{'REPETIDOS':<28}{'grupos':>8}{'sobran':>8}{'ocupan':>11}"]
    for c, name in NAMES:
        g = [x for x in G if x["c"] == c]
        out.append(f"{name:<28}{len(g):>8}{sum(len(x['f']) - 1 for x in g):>8}{human(sum(x['b'] for x in g)):>11}")
    out.append("Las parecidas no son copias: míralas una a una antes de decidir.")

    if "contra" in data:
        new = sorted(data["nuevo"], key=lambda i: -F[i][2])
        out += ["", f"LO QUE NO ESTÁ EN {data['contra']['nombre']}", f"  {len(new)} ficheros, {human(sum(F[i][2] for i in new))}" if new else "  Nada: ya está todo."]
        out += [f"  {human(F[i][2]):>9}  {path(i)}" for i in new[:top]]
        if len(new) > top:
            out.append(f"  … y {len(new) - top} más en el visor")
    sure = [g for g in G if g["c"] in ("identicas", "misma", "videos", "audios")]
    rows = []
    for g in sure[:top]:
        rows.append(f"  {human(g['b'])}  se queda: {path(g['f'][0])}")
        rows += [f"  {'':<9} repetido: {path(i)}" for i in g["f"][1:4]]
        if len(g["f"]) > 4:
            rows.append(f"  {'':<9} y {len(g['f']) - 4} más")
    part("LO REPETIDO QUE MÁS OCUPA", rows)
    if len(sure) > top:
        out.append(f"  … y {len(sure) - top} grupos más en el visor")
    twin = [x for x in data["iguales"] if x["n"] >= 3 and max(x["pa"], x["pb"]) >= 50]
    rows = []
    for x in twin[:top]:
        a, b, p = (x["a"], x["b"], x["pa"]) if x["pa"] >= x["pb"] else (x["b"], x["a"], x["pb"])
        rows += [f"  {p:>3} % de  {short(a)}", f"     está en  {short(b)}"]
    part("CARPETAS QUE SE REPITEN", rows)

    sizes = [0] * len(C)
    for f in F:
        sizes[f[0]] += f[2]
    big = sorted(range(len(C)), key=lambda n: -sizes[n])[:top]
    part("CARPETAS QUE MÁS PESAN (sin contar subcarpetas)", [f"  {human(sizes[n]):>9}  {short(C[n])}" for n in big if sizes[n]])
    part("FICHEROS MÁS GRANDES", [f"  {human(F[i][2]):>9}  {path(i)}" for i in sorted(range(len(F)), key=lambda i: -F[i][2])[:top]])
    zips = [z for z in data["zips"] if z["fuera"] == z["n"]]
    part("ZIP QUE YA ESTÁN DESCOMPRIMIDOS", [f"  {human(F[z['i']][2]):>9}  {path(z['i'])}\n     la mayoría, en  {short(z['donde'])}" for z in zips[:top]], len(zips))
    part("YA ESTÁN EN OTROS DISCOS", [f"  {len(d['hay']):>6} ficheros en «{d['nombre']}», visto el {d['fecha']}" for d in data["discos"]])
    odd = [(len(data[k]), t) for k, t in (("rotas", "fotos que no se abren"), ("danados", "vídeos, documentos y ZIP que parecen dañados"), ("enlaces", "accesos directos que no llevan a nada"), ("extension", "con la extensión cambiada"), ("delicados", "con datos delicados, por su nombre"), ("versiones", "documentos con varias versiones"), ("vacias", "carpetas vacías"),
                                          ("temporales", "ficheros temporales"), ("nube", "solo en la nube, sin mirar"), ("errores", "avisos de lectura"))]
    part("OTRAS COSAS", [f"  {n:>6}  {t}" for n, t in odd if n])
    return "\n".join(out)


def tidy(argv: list[str]) -> tuple[list[str], int]:
    """Takes out --lista, and puts together a path with spaces written without quotes."""
    argv, top = list(argv), 15
    if "--lista" in argv:
        n = argv.index("--lista")
        try:
            top = max(1, int(argv[n + 1]))
        except (IndexError, ValueError):
            raise SystemExit("Detrás de --lista va un número, por ejemplo: --lista 10")
        del argv[n:n + 2]
    stop = next((n for n, a in enumerate(argv) if a.startswith("--")), len(argv))
    whole = " ".join(argv[:stop])
    if stop > 1 and not all(Path(a.strip('"')).is_dir() for a in argv[:stop]) and Path(whole).is_dir():
        argv[:stop] = [whole]
    return argv, top


def main(argv: list[str]) -> int:
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if {"-h", "--help", "--ayuda"} & set(argv):
        print(__doc__)
        return 0
    argv, top = tidy(argv)
    if {"--discos", "--olvidar", "--enviar-a"} & set(argv):
        import repetidas
        return repetidas.main(argv)
    if not argv or argv[0].startswith("--"):
        try:
            folder = input("¿Qué carpeta compruebo? (pégala o arrástrala aquí): ").strip().strip('"')
        except EOFError:
            folder = ""
        if not folder:
            print(__doc__)
            return 2
        argv.insert(0, folder)
    import repetidas
    return repetidas.main(argv, lambda data: print("\n" + summary(data, top)), top)


if __name__ == "__main__":
    if PYTHON.exists() and Path(sys.prefix).resolve() != (HERE / ".venv").resolve():      # any «python» will do: the program uses its own
        child = subprocess.Popen([str(PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]])
        while True:
            try:
                raise SystemExit(child.wait())
            except KeyboardInterrupt:                                   # Ctrl+C reaches the child too: let it finish
                pass
    try:
        raise SystemExit(main(sys.argv[1:]))
    except ModuleNotFoundError as e:
        raise SystemExit(f"Falta instalar el programa ({e.name}). Haz doble clic en instalar.bat, o lanza: python instalar.py") from None
