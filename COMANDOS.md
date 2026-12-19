# Comandos y opciones

[Inicio](README.md) · [Instalar](INSTALAR.md) · [Cómo se usa](COMO-USARLO.md) · **Órdenes** · [Cómo funciona](COMO-FUNCIONA.md)

Todo desde PowerShell, en la carpeta del programa:
```powershell
cd "C:\carpeta\del\programa"
```

## Comprobar una carpeta (lo más directo)
Vale desde cualquier sitio y con el `python` normal; él usa el suyo. Enseña el resumen en la ventana y abre el visor.
```powershell
python comprobar.py "C:\Mis fotos"
```
| Añadido | Para qué |
|---|---|
| otra carpeta detrás | las analiza juntas |
| `--contra "D:\Copia"` | **qué trae de nuevo**: lo que no está en esa copia (otra carpeta o un disco recordado) |
| `--recordar "USB azul"` | guarda qué hay en esa carpeta, para comparar otro día **con el disco desenchufado** |
| `--integridad` | lee todo entero y avisa si algún fichero se ha estropeado desde la última vez (la primera solo toma nota) |
| `--enviar-a` | sin carpeta: pone «Buscar repetidas» en **botón derecho › Enviar a** del Explorador. Explica qué crea y pregunta antes. Se quita borrando ese acceso directo (Windows + R, `shell:sendto`) |
| `--arbol` | **solo el árbol de carpetas con lo que ocupa cada una**, también `node_modules` y `.git`. Con `--niveles 4` baja más (por defecto 3) y con `--lista 30` enseña más de cada nivel |
| `--node-modules` | **solo localiza todos los `node_modules`**: lo que ocupan, cuándo se tocó el proyecto y si se pueden volver a instalar. No analiza nada más. Deja la lista para Excel en `informes\` |
| `--informe` | guarda el resultado en una página y un PDF, en `informes\` |
| `--solo-fotos` | solo fotos y vídeos: más rápido en carpetas con de todo |
| `--saltar NOMBRE` | no entra en las carpetas que se llamen así (se puede repetir) |
| `--solo-texto` | solo el resumen, sin visor; termina solo |
| `--lista 30` | enseña 30 de cada cosa en vez de 15 |
| `--sin-abrir` · `--puerto 8822` | como abajo |
| sin carpeta | la pregunta (se puede arrastrar a la ventana) |

Sin carpeta: `--discos` enseña los discos recordados y `--olvidar "USB azul"` olvida uno. Valen también con `repetidas.py`.

Ejemplos:
```powershell
python comprobar.py "E:\Fotos" --recordar "USB azul"
```
```powershell
python comprobar.py "C:\Movil nuevo" --contra "USB azul"
```

**Carpetas enormes** (cientos de miles de ficheros): la primera vez es la larga; va diciendo cuánto queda. Se puede parar con Ctrl+C o cerrando la ventana: lo ya mirado queda apuntado y la siguiente vez sigue. Nunca hay dos análisis a la vez: el segundo espera.

No usa Internet.

Pon `python` delante: en muchos PC los `.py` solos no arrancan.

## Analizar
| Orden | Para qué |
|---|---|
| doble clic en `Buscar repetidas.bat` | analiza la carpeta donde está el `.bat` y sus subcarpetas |
| arrastrar carpetas encima del `.bat` | las analiza todas juntas (por ejemplo, dos copias de seguridad de discos distintos) |
| `.\.venv\Scripts\python repetidas.py "C:\Fotos"` | lo mismo, escrito |
| `.\.venv\Scripts\python repetidas.py "D:\Copia 2023" "E:\Movil"` | varias carpetas a la vez |
| `… --sin-abrir` | no abre el navegador; enseña la dirección |
| `… --puerto 8822` | puerto fijo (por defecto, uno libre cualquiera) |
| `… --ayuda` | ayuda corta |

Se niega con un disco entero (`C:\`), la carpeta de usuario completa y las de Windows o programas. **Ninguna orden borra, mueve ni cambia ficheros.**

## Comprobar y medir
| Orden | Para qué |
|---|---|
| `.\.venv\Scripts\python pruebas.py` | todos los tests, con fotos, vídeos y documentos inventados (segundos) |
| `.\.venv\Scripts\python pruebas.py Find.test_identical` | uno solo |
| `.\.venv\Scripts\python pruebas.py --medir "C:\Fotos" 60` | cuánto cambian 60 fotos reales al guardarlas otra vez (en memoria, sin verlas); sirve para ajustar los límites de `analisis.py` |
| `.\.venv\Scripts\python demo.py "C:\carpeta\nueva"` | crea una carpeta inventada (fotos, vídeos, documentos) para probar el visor |
| `node --check visor\visor.js` | que la página no tenga errores de escritura |

## Variables
| Variable | Para qué |
|---|---|
| `FOTOS_FFMPEG` | carpeta de `ffmpeg.exe`, si no está en `C:\ffmpeg\bin` ni en el PATH |

## Instalar o mover de sitio
| Orden | Para qué |
|---|---|
| `instalar.bat` o `python instalar.py` | crea el Python propio, instala las librerías, genera `Buscar repetidas.bat` y dice si encuentra ffmpeg. Ver [INSTALAR.md](INSTALAR.md) |

## Qué guarda y dónde (solo en `indice\`, dentro del programa)
| Fichero | Qué es |
|---|---|
| `indice.db` · `grises.bin` | lo ya averiguado de cada fichero, para no repetirlo (unos 5 MB por cada 1.000 fotos). |
| `historial.json` | totales de los últimos 12 análisis de cada carpeta |
| `estado.json` | lo que has marcado, los grupos descartados y por dónde vas en «Revisar por turnos» |
| `diario.json` | qué se ha quitado, cuándo y dónde queda otra copia |
| `audios.json` | huella de los audios ya escuchados |
| `discos\*.npz` | lo recordado de cada disco: nombres, tamaños y huellas, no las fotos |
| `huellas.json` | huella de cada fichero entero, **solo si pides** comprobar si hay estropeados |
| `textos.json` | el texto leído de las capturas, **solo si lo pides** |

Se puede borrar la carpeta `indice\` entera: solo se pierde eso y la siguiente vez tarda más.
