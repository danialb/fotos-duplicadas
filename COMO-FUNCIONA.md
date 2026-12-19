# Cómo funciona por dentro

[Inicio](README.md) · [Instalar](INSTALAR.md) · [Cómo se usa](COMO-USARLO.md) · [Órdenes](COMANDOS.md) · **Cómo funciona**

Para quien quiera saber cómo decide que dos fotos son la misma, o leer el código.

## El recorrido

1. **Recorre** las carpetas que le digas. No sigue enlaces, no entra en `node_modules`, `.git` y parecidas, y no abre los ficheros que solo están en la nube, para no descargarlos.
2. **Compara**: primero los ficheros, luego las fotos, los vídeos, los audios, los ZIP y los documentos.
3. **Apunta** lo que ha averiguado, para no repetirlo.
4. **Enseña** el resultado: un pequeño servidor en tu propio PC y una página en el navegador.

Todo es de solo lectura. El programa no tiene ninguna orden de borrar, mover o renombrar tus ficheros, y una prueba vigila que siga así.

## Cómo decide

| Qué | Cómo lo sabe | Seguridad |
|---|---|---|
| **Idénticas** | mismo tamaño, después el principio y el final, y al final **todos los bytes**, uno a uno | total |
| **Misma foto** | una miniatura gris de 64×64, los colores y la forma; si encajan, compara las dos fotos con más detalle. Así, una captura con otra hora no pasa por la misma | muy alta |
| **Mismo vídeo** | dura lo mismo (0,08 s de margen) **y** enseña el mismo fotograma | alta; podría ser uno recortado |
| **Mismo audio** | dura lo mismo (0,6 s de margen) y suena igual en los primeros 40 segundos | alta |
| **Parecidas** | casi iguales, o hechas con menos de 20 segundos de diferencia y muy parecidas | solo una sugerencia |
| **ZIP ya descomprimido** | cada fichero de dentro está fuera con el mismo tamaño y la misma suma de control | muy alta |
| **Versiones de un documento** | se llaman igual quitando «v2», «final», «(1)»…, o comparten la mayor parte del texto | una sugerencia |
| **Copias de un proyecto** | comparten al menos la mitad de los ficheros, idénticos, y cinco como mínimo | hay que mirar qué tiene cada una de más |
| **En un disco recordado** | mismo tamaño y mismos principio y final, o misma foto | alta; sin el disco no se puede comprobar cada byte |
| **Dañados** | el fichero está lleno de ceros, le falta el final o su índice no se lee | una sospecha |

**Cuál propone conservar**, por este orden: la de más resolución, la que conserva la fecha, la que pesa más, la que no está en una carpeta de descargas o de copias, la que no parece una copia por el nombre y la más antigua. En las ráfagas, la más nítida. Tus favoritas y tu carpeta buena van siempre por delante.

## Qué te protege al limpiar

- Las acciones sobre copias (por carpetas, con reglas, «marcar entera») **solo marcan un fichero si queda otra copia sin marcar**.
- En la criba, las series y las capturas caducadas eliges ficheros que pueden ser únicos: ahí no hay copia que comprobar, y al abrir para borrar te lo avisa.
- Justo antes de abrir el Explorador se comprueba otra vez que la otra copia sigue ahí: byte a byte si son idénticas.
- Una carpeta con partes sin mirar no se propone nunca entera.
- Los proyectos de programación se ocultan, porque ahí las copias suelen hacer falta. Se reconocen por ficheros como `package.json`, `pom.xml` o `requirements.txt`.

## Por qué va rápido

- Cada fichero se recuerda por su ruta, tamaño y fecha. Mientras no cambien, no se vuelve a abrir.
- Los ficheros que ya se compararon byte a byte no se vuelven a leer.
- Las fotos se ordenan por forma y brillo. Si el brillo medio de dos fotos es muy distinto, no pueden ser la misma, y se descartan sin mirarlas. Es una cuenta exacta: una prueba comprueba que salen los mismos grupos que comparándolas todas con todas.
- Se guarda cada pocos segundos, así que se puede cerrar a medias.

## El visor y la seguridad

- Escucha solo en `127.0.0.1`, en un puerto libre, con una clave distinta cada vez dentro de la dirección.
- Rechaza las peticiones que no lleven esa clave o que vengan de otra página.
- Los ficheros se piden **por número**, nunca por ruta: no se puede usar para leer otra cosa de tu PC.
- La página no carga nada de Internet.
- `ffmpeg` se llama sin permiso para usar la red, y Git sin permiso para escribir ni conectarse.

## Mapa del código

| Fichero | Qué hace |
|---|---|
| `comprobar.py` | la orden principal: resumen en la ventana y visor |
| `repetidas.py` | une todo: análisis, historial, opciones y servidor del visor |
| `analisis.py` | el motor: recorrer, idénticos, fotos, vídeos y cuál conservar |
| `indice.py` | lo ya averiguado, en `indice/` (SQLite y miniaturas grises) |
| `sonido.py` · `pelicula.py` | audios y vídeos con ffmpeg |
| `ventana.py` | lo que se le pide a Windows: fotograma de un vídeo, abrir con ficheros seleccionados, espacio libre y Papelera |
| `documentos.py` | leer Word, Excel, CSV, ZIP… sin ejecutar nada de dentro |
| `texto.py` | leer el texto de las capturas con Windows, solo si lo pides |
| `extras.py` | ZIP ya fuera, delicados, dañados, versiones, accesos rotos y proyectos |
| `discos.py` | discos recordados y ficheros estropeados con el tiempo |
| `modulos.py` · `repos.py` · `arbol.py` | `node_modules`, repositorios de Git y árbol de espacio |
| `memoria.py` | marcas, diario y búsqueda en los textos |
| `informe.py` | el informe en página y PDF |
| `visor/` | la página: `visor.html`, `visor.css` y `visor.js` |
| `instalar.py` | deja el programa listo en tu PC |
| `pruebas.py` · `demo.py` | pruebas y carpeta de ejemplo, con datos inventados |

## Probar un cambio

```powershell
.\.venv\Scripts\python pruebas.py
```

Usa solo fotos, vídeos y documentos inventados, en carpetas temporales. Para mirar el visor, crea una carpeta con `demo.py`, nunca con fotos de otra persona. Añadiendo el nombre de un apartado a la dirección se abre directamente en él, por ejemplo `#arbol` o `#criba`.
