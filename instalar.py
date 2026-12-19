"""Deja el programa listo: su propio Python con las dos librerías que usa y el lanzador «Buscar repetidas.bat» con la ruta de esta carpeta.
Solo escribe dentro de esta carpeta. Se puede repetir sin problema. Uso: doble clic en instalar.bat, o  python instalar.py"""
import os
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
LAUNCHER = """@echo off
chcp 65001 >nul
title Fotos repetidas
rem Analiza la carpeta donde esta este fichero, o las que se le arrastren encima. No borra nada.
rem Lo ha creado instalar.py. Si mueves el programa de sitio, vuelve a lanzar instalar.bat.
set "PROGRAMA={here}"
if not exist "%PROGRAMA%\\repetidas.py" (echo No encuentro el programa en %PROGRAMA% & echo. & pause & exit /b 1)
if "%~1"=="" ("%PROGRAMA%\\.venv\\Scripts\\python.exe" "%PROGRAMA%\\repetidas.py" "%~dp0.") else ("%PROGRAMA%\\.venv\\Scripts\\python.exe" "%PROGRAMA%\\repetidas.py" %*)
echo.
pause
"""


def launcher() -> Path:
    to = HERE / "Buscar repetidas.bat"
    to.write_text(LAUNCHER.replace("{here}", str(HERE).replace("%", "%%")), encoding="utf-8", newline="\r\n")
    return to


def main() -> int:
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if sys.version_info < (3, 12):
        print(f"Hace falta Python 3.12 o posterior y este es el {sys.version.split()[0]}. Bájalo de https://www.python.org/downloads/")
        return 1
    if not PYTHON.exists():
        print("1/3  Creando el Python propio del programa…")
        venv.create(VENV, with_pip=True)
    print("2/3  Instalando las librerías (necesita Internet solo esta vez)…")
    if subprocess.run([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", str(HERE / "requirements.txt")]).returncode:
        print("No se han podido instalar. ¿Hay Internet? Vuelve a probar.")
        return 1
    print("3/3  Creando el lanzador…")
    if os.name == "nt":
        print(f"     {launcher()}")
    found = subprocess.run([str(PYTHON), "-c", "import pelicula as p; print(p.FFMPEG or '', p.FFPROBE or '', sep='|')"], capture_output=True, text=True, encoding="utf-8", cwd=HERE).stdout.strip().split("|")
    if len(found) == 2 and all(found):
        print(f"\nffmpeg encontrado: {found[0]}")
    else:
        print("\nffmpeg no está (es opcional: vista previa de vídeos AVI, MKV o WMV, tira de momentos y audios repetidos).\nCómo ponerlo: INSTALAR.md, apartado «ffmpeg».")
    print('\nListo. Prueba con:  python comprobar.py "C:\\la\\carpeta\\que\\quieras"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
