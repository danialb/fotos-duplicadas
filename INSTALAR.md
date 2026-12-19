# Instalar

[Inicio](README.md) · **Instalar** · [Cómo se usa](COMO-USARLO.md) · [Órdenes](COMANDOS.md) · [Cómo funciona](COMO-FUNCIONA.md)

Necesitas Windows 10 u 11 y Python. **ffmpeg** es opcional, pero recomendable si tienes vídeos.

## 1. Python

1. Baja Python **3.12 o posterior** de [python.org](https://www.python.org/downloads/).
2. En la primera pantalla del instalador, marca la casilla para añadir Python al **PATH**.
3. Compruébalo en una ventana nueva de PowerShell:

```powershell
python --version
```

Probado con Python 3.14.

## 2. El programa

1. Descarga el proyecto: botón verde **Code › Download ZIP**, y descomprímelo donde quieras que se quede. O con Git:

```powershell
git clone https://github.com/danialb/fotos-duplicadas.git
```

2. Haz doble clic en **`instalar.bat`**.

Crea un Python propio dentro de la carpeta, instala Pillow y NumPy y genera el lanzador `Buscar repetidas.bat`. No escribe nada fuera de la carpeta del programa. Necesita Internet solo en este paso.

Si lo prefieres a mano, desde la carpeta del programa:

```powershell
python instalar.py
```

## 3. ffmpeg (opcional)

### Para qué sirve

| | Sin ffmpeg | Con ffmpeg |
|---|---|---|
| Fotos, documentos y ficheros idénticos | ✔ | ✔ |
| Ver vídeos MP4, MOV y WebM que el navegador entiende | ✔ | ✔ |
| Ver AVI, MKV, WMV, MPG, FLV… y los vídeos que el navegador no entiende | — | ✔ |
| Tira de 12 momentos debajo de cada vídeo | — | ✔ |
| Saber cuánto dura un AVI, MKV o WMV, y encontrar el mismo vídeo en esos formatos | — | ✔ |
| Encontrar el mismo audio con otra calidad o formato | — | ✔ |

Hacen falta dos programas, `ffmpeg.exe` y `ffprobe.exe`. Vienen juntos. El proyecto ffmpeg solo publica el código fuente; en [su página de descargas](https://ffmpeg.org/download.html) enlaza las versiones ya preparadas para Windows. Aquí usamos las de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/).

Elige **una** de las dos formas.

### Forma A: con winget, una orden

```powershell
winget install --id Gyan.FFmpeg --exact
```

Cierra PowerShell y ábrelo de nuevo: hasta entonces no lo encuentra. Si dice que no conoce `winget`, usa la forma B.

### Forma B: a mano

1. Entra en [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) y, en **release builds**, baja **`ffmpeg-release-essentials.zip`**. Con esa versión basta.
2. Descomprímelo. Sale una carpeta con un nombre largo, como `ffmpeg-9.1-essentials_build`.
3. Cámbiale el nombre a `ffmpeg` y muévela a `C:\`. Tiene que quedar así:

```
C:\ffmpeg\bin\ffmpeg.exe
C:\ffmpeg\bin\ffprobe.exe
```

No hace falta tocar el PATH: el programa mira en `C:\ffmpeg\bin` por su cuenta.

Si quieres comprobar que la descarga está bien, esta orden da una huella que debe coincidir con la del enlace `.sha256` que hay junto al ZIP:

```powershell
Get-FileHash "$HOME\Downloads\ffmpeg-release-essentials.zip"
```

### Si lo tienes en otro sitio

El programa lo busca en este orden: la variable `FOTOS_FFMPEG`, `C:\ffmpeg\bin`, `C:\ffmpeg` y las carpetas del PATH. Para indicarle otra carpeta, la que contiene `ffmpeg.exe`:

```powershell
setx FOTOS_FFMPEG "D:\Programas\ffmpeg\bin"
```

Abre una ventana nueva para que haga efecto.

### Comprobarlo

Vuelve a lanzar `instalar.bat`: al final dice **«ffmpeg encontrado»** y dónde, o que no está.

### Cómo se usa ffmpeg aquí

Solo lee tus vídeos y audios. Las vistas previas se hacen en memoria y no se guardan. El programa lo llama sin permiso para usar la red.

## 4. Comprobar que todo funciona

Las pruebas usan fotos, vídeos y documentos inventados:

```powershell
.\.venv\Scripts\python pruebas.py
```

Para ver el visor sin usar tus fotos, crea una carpeta de ejemplo (necesita ffmpeg para los vídeos) y analízala:

```powershell
.\.venv\Scripts\python demo.py "C:\Fotos de ejemplo"
```

```powershell
python comprobar.py "C:\Fotos de ejemplo"
```

## Botón derecho del Explorador (opcional)

Pone «Buscar repetidas» en **botón derecho › Enviar a**. Explica qué va a crear y pregunta antes:

```powershell
python comprobar.py --enviar-a
```

Para quitarlo: tecla Windows + R, escribe `shell:sendto` y borra «Buscar repetidas».

## Mover, actualizar y quitar

- **Mover la carpeta:** vuelve a lanzar `instalar.bat` en el sitio nuevo. Los `.bat` que hayas copiado a otras carpetas se sustituyen por el nuevo.
- **Actualizar:** descarga la versión nueva encima, o `git pull`, y lanza `instalar.bat`. Conserva la carpeta `indice` para no empezar de cero.
- **Quitar:** borra la carpeta del programa y las copias del `.bat`. No deja nada más, salvo el acceso de «Enviar a», si lo pusiste.

## Problemas frecuentes

| Qué pasa | Qué hacer |
|---|---|
| `python` no se reconoce | Python no está en el PATH: reinstálalo marcando esa casilla, o usa `py` en lugar de `python`. |
| Al escribir `python` se abre la Microsoft Store | Instala Python de python.org, o desactiva los alias `python.exe` en Configuración › Aplicaciones › Alias de ejecución. |
| «Falta instalar el programa» | Lanza `instalar.bat`. |
| Escribo solo `comprobar.py` y no arranca | Pon `python` delante. |
| Los vídeos AVI o MKV no se ven | Falta ffmpeg: apartado 3. |
| «No analizo… es un disco entero» | Elige una carpeta de ese disco. |
| «Esperando: hay otro análisis en marcha» | Solo se hace uno a la vez. Espera o cierra la otra ventana. |
| El antivirus avisa | El programa es código que puedes leer y no incluye ningún `.exe`. No desactives el antivirus: mira qué fichero señala. |
