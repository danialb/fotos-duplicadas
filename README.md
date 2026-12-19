# Fotos repetidas

Encuentra fotos, vídeos y ficheros repetidos en las carpetas que tú elijas, te enseña en qué se va el espacio y te ayuda a decidir qué sobra.

**No borra, mueve ni cambia ningún fichero.** Te dice cuáles sobran, te los enseña y los abre en el Explorador ya seleccionados. Borrar lo haces tú.

![Resumen del visor](capturas/resumen.png)

- **Todo pasa en tu PC.** Sin Internet, sin cuentas y sin enviar nada a ningún sitio.
- **Aguanta carpetas enormes.** Recuerda lo que ya ha mirado: la segunda vez va mucho más rápido, y si cierras a medias, sigue desde ahí.
- **Para Windows 10 y 11.** Escrito en Python, con un visor que se abre en tu navegador.

> Las capturas de esta página son de fotos inventadas.

## Empezar

1. Instala [Python](https://www.python.org/downloads/) 3.12 o posterior.
2. Descarga este proyecto y haz doble clic en **`instalar.bat`**.
3. Analiza una carpeta:

```powershell
python comprobar.py "C:\Mis fotos"
```

O arrastra la carpeta encima de **`Buscar repetidas.bat`**, que crea el instalador.

El paso a paso, con la instalación de **ffmpeg** para los vídeos, está en **[INSTALAR.md](INSTALAR.md)**.

## Qué hace

| | |
|---|---|
| **Repetidos** | Ficheros idénticos, comprobados byte a byte. La misma foto con otro tamaño o formato. El mismo vídeo o audio recomprimido. Ráfagas y capturas casi iguales. |
| **Limpiar rápido** | Decidir por carpetas, modo rápido con el teclado, criba por hojas de 60 para lo que no es copia, y marcar con reglas, que nunca marcan la última copia. |
| **Antes de borrar** | Comprueba que queda otra copia buena, abre cada carpeta con todo seleccionado y apunta en un diario qué quitaste y dónde está la otra. |
| **Espacio** | Árbol de carpetas, mapa, por extensión, por antigüedad, series de datos antiguas, instaladores y un objetivo: «quiero liberar 20 GB». |
| **Copias de seguridad** | «¿Puedo quitar esta copia?», qué trae de nuevo una carpeta, y comparar con un USB sin enchufarlo. |
| **Programación** | Todos los `node_modules`, copias de un mismo proyecto y repositorios de Git con cambios sin subir. |
| **Ver** | Galería, por días y viajes, comparador con cortina y diferencias, vista previa de vídeos y documentos, y búsqueda por el texto de las capturas. |

![Decidir por carpetas](capturas/decidir.png)
![Árbol de carpetas](capturas/arbol.png)
![Modo rápido](capturas/rapido.png)
![Criba rápida](capturas/criba.png)

## Órdenes más usadas

| Orden | Para qué |
|---|---|
| `python comprobar.py "C:\Fotos"` | analizar y abrir el visor |
| `python comprobar.py "C:\Nueva" --contra "D:\Copia"` | qué hay en la nueva que no esté en la copia |
| `python comprobar.py "E:\Fotos" --recordar "USB azul"` | recordar un disco para comparar sin enchufarlo |
| `python comprobar.py "C:\Cosas" --arbol` | solo el árbol con lo que ocupa cada carpeta |
| `python comprobar.py "C:\Proyectos" --node-modules` | solo localizar los `node_modules` |
| `python comprobar.py --ayuda` | todas |

## Guías

- **[INSTALAR.md](INSTALAR.md)**: Python, ffmpeg, comprobar que funciona, actualizar y quitar.
- **[COMO-USARLO.md](COMO-USARLO.md)**: el visor, apartado por apartado.
- **[COMANDOS.md](COMANDOS.md)**: todas las órdenes, las variables y qué guarda.
- **[COMO-FUNCIONA.md](COMO-FUNCIONA.md)**: cómo decide, qué te protege y el mapa del código.

## Privacidad

El visor solo escucha en tu propio PC (`127.0.0.1`), con una clave nueva en cada arranque.

Lo que recuerda queda en la carpeta **`indice`** del programa: nombres y rutas de tus ficheros, miniaturas pequeñas en gris y, solo si lo pides, el texto de tus capturas. **No la compartas ni la subas a ningún sitio.** El `.gitignore` ya la deja fuera, igual que `informes`.

## Límites

- «Misma foto», «mismo vídeo» y «mismo audio» son muy probables, pero no exactos: míralos antes de borrar. «Idénticas» sí está comprobado byte a byte.
- Las fotos HEIC y RAW solo se comparan como ficheros idénticos.
- No analiza un disco entero ni las carpetas de Windows: hay que darle una carpeta.
- Dos copias en el mismo disco no protegen si ese disco se rompe.
- Se ofrece sin garantía. Borra a la Papelera y no la vacíes hasta comprobar el resultado.

## Licencia

[MIT](LICENSE). Usa [Pillow](https://python-pillow.github.io/) y [NumPy](https://numpy.org/), que se instalan aparte. [ffmpeg](https://ffmpeg.org/) es opcional, no va incluido y tiene su propia licencia.

Contacto: admin@danielgallego.dev
