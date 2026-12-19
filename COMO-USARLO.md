# Cómo se usa

[Inicio](README.md) · [Instalar](INSTALAR.md) · **Cómo se usa** · [Órdenes](COMANDOS.md) · [Cómo funciona](COMO-FUNCIONA.md)

Busca ficheros repetidos y fotos parecidas en las carpetas que tú elijas y te las enseña en un visor con gráficos. **No borra, mueve ni cambia nada**, y no se conecta a Internet.

## Empezar
1. Copia **`Buscar repetidas.bat`** a la carpeta que quieras analizar (mira también todas sus subcarpetas) y haz **doble clic**.
   O deja el `.bat` donde quieras y **arrástrale encima** una o varias carpetas: las analiza juntas.
   O **escríbelo**: en PowerShell, desde la carpeta del programa (o con la ruta entera de `comprobar.py` desde cualquier sitio). Enseña el resumen ahí mismo y abre el visor:
   ```powershell
   python comprobar.py "C:\Mis fotos"
   ```
2. Espera. La primera vez mira foto a foto (19.000 ficheros: unos 2 minutos). Las siguientes son mucho más rápidas.
3. Se abre el visor en el navegador. Deja la ventana negra abierta mientras lo miras; al cerrarla, se acaba.

No acepta un disco entero (`C:\`), tu carpeta de usuario completa ni las carpetas de Windows: hay que elegir una concreta.

**El menú** enseña los 8 apartados que más se usan. «Ver todo» enseña el resto.

## Limpiar rápido, en este orden
1. **Por dónde empezar**: los pasos ordenados por lo que más libera, y las carpetas enteras que ya están en otro sitio.
2. **Decidir por carpetas**: cada tarjeta es un grupo de carpetas con los mismos ficheros. Pulsas «Me quedo con esta» y se marcan todas las copias de las otras.
3. **Modo rápido**: un grupo en pantalla, en grande. **Intro** = quedarme la propuesta · **1 a 9** = quedarme esa · **→** = todas se quedan · **←** = deshacer. Recuerda por dónde ibas.
   **Criba rápida**: para fotos y capturas que no son copias. Por hojas de 60 (eliges unas y dices si sobran esas o el resto) o una a una: **←** sobra, **→** se queda, **↑** deshacer.
   **Objetivo de espacio**: dices cuántos GB quieres liberar y te da la lista más corta de decisiones seguras.
4. **Marcar con reglas**: «la más antigua», «la de más calidad», «las de esta carpeta»… Enseña qué marcaría antes de hacerlo.
5. **Borrar lo marcado**: abre cada carpeta en el Explorador **con todos los marcados ya seleccionados**. Pulsas Supr allí, vuelves, y el visor los quita solo.

**Diario de lo quitado:** qué quitaste, qué día y dónde queda una igual, también si está en un USB recordado. Sirve además para lo que moviste. No guarda los ficheros: si no queda otra copia, mira en la Papelera.

**Papelera:** en «Por dónde empezar», «Borrar lo marcado» y el diario te dice cuánto ocupa. Hasta vaciarla no se gana espacio.

**«A salvo»:** en la criba, cada foto dice si está también en otro disco («a salvo») o en este mismo («hay otra»). Si no pone nada, no consta otra copia.

**Protecciones:** las reglas nunca marcan la última copia. Antes de abrir para borrar se vuelve a comprobar, byte a byte si son idénticas, que la otra copia sigue ahí. Las favoritas y tu **carpeta buena** (botón derecho sobre una carpeta) no se pueden marcar. Los **proyectos de programación** no se enseñan, porque ahí las copias suelen hacer falta: se cambia en los filtros, y con el botón derecho se corrige si una carpeta está mal clasificada.

## Qué enseña
| Apartado | Para qué |
|---|---|
| Resumen | cuánto ocupa todo, gráficos por tipo, año y carpeta, por dónde empezar y qué ha cambiado desde la última vez |
| Idénticas | el mismo fichero, comprobado byte a byte. Lo más seguro |
| Misma foto | la misma imagen con otro tamaño, calidad o formato (por ejemplo, reenviada por WhatsApp) |
| Mismo vídeo | duran lo mismo y enseñan el mismo fotograma |
| Mismo audio | la misma canción o nota de voz con otra calidad o formato |
| Parecidas | ráfagas y fotos casi iguales. **No son copias**: hay que mirarlas |
| Capturas casi iguales | capturas que cambian muy poco |
| **Revisar por turnos** | los grupos de 20 en 20, recordando por dónde ibas |
| Grandes repetidos | ficheros grandes de cualquier tipo que están más de una vez |
| Carpetas repetidas | carpetas cuyo contenido ya está en otra |
| **Copias de un proyecto** | carpetas de código que comparten la mitad o más de sus ficheros: cuál se tocó más tarde y **qué tiene cada una que no esté en las otras** |
| **Repositorios** | los de Git, los repetidos y si alguno tiene cambios sin guardar o sin subir. No usa Internet ni cambia nada en ellos |
| **Series por fecha o número** | volcados y datos como «productos_1, productos_2…», y lo que ocupan los antiguos |
| **Instaladores** | juntos por programa y versión |
| **Carpetas node_modules** | todas, también las que el análisis se salta: tamaño, última vez que se tocó el proyecto y si se pueden reinstalar. «Abrir la ubicación» la deja seleccionada |
| Mismo nombre, distinto | se llaman igual pero por dentro no lo son |
| ZIP ya descomprimidos | ZIP cuyo contenido ya está suelto en otra carpeta |
| Versiones de documentos | «contrato», «contrato v2», «contrato final», con un botón para ver qué cambia |
| **¿Puedo quitar esta copia?** | eliges una carpeta entera y te dice si todo está ya en otro sitio, qué falta y qué está en peor calidad |
| **Sin copia** | fotos y vídeos que solo tienes una vez |
| Comparar dos carpetas | fichero a fichero: qué falta en cada lado y qué ha cambiado |
| Dañados | fotos, vídeos, PDF, Office y ZIP que parecen a medias, y si hay otro bueno con el mismo nombre |
| **Otros discos** | lo que ya tienes en un disco o USB, sin enchufarlo (antes hay que recordarlo, ver `COMANDOS.md`) |
| Ficheros estropeados | avisa si un fichero ha cambiado por dentro sin que nadie lo tocara; la primera vez solo toma nota |
| Favoritas | las que eliges con la estrella (tecla F en grande) |
| Por extensión · Por antigüedad | cuánto ocupa cada tipo, y lo que no tocas desde hace años |
| Por días y viajes | las fotos agrupadas por fechas |
| WhatsApp y reenviadas | repetidas, memes, stickers, vídeos y audios que llegan por mensajería |
| **Texto de las capturas** | buscar por lo que pone en ellas |
| **Árbol de carpetas** | lo que ocupa cada carpeta con sus subcarpetas; se abre y se cierra por niveles |
| Capturas caducadas | códigos, envíos, entradas y citas antiguas, por el texto que llevan. Antes hay que pulsar «Leer las capturas» |
| Mapa de espacio | rectángulos según lo que ocupa cada cosa; se entra en las carpetas pulsando |
| Todos los ficheros | lista ordenable con los más grandes primero |
| Galería | todas las fotos y vídeos por fecha, con pase de fotos |
| Para revisar | ficheros delicados por su nombre (DNI, claves, certificados), dañadas, vacías, borrosas, casi negras, con ubicación dentro, extensión que engaña… |

**Mostrar 15, 30, 45…** (arriba): cuántos salen de cada cosa en todas las listas; se recuerda. Debajo de cada lista, «Ver 15 más».

Arriba hay un buscador y filtros por carpeta, tipo, año y tamaño que valen para todos los apartados.

**Botón derecho** sobre cualquier fichero (tarjetas, listas, galería, mapa o en grande): **abrir la ubicación**, ver en grande, ver sus copias, marcar «Me sobra», copiar la ruta o ver su carpeta. También vale sobre las carpetas del mapa. Con Mayúsculas sale el menú normal del navegador.

**Informe:** en el Resumen, «Guardar un informe» descarga una página para guardar o imprimir.

**Comparar:** pulsa una foto. «Lado a lado», «Cortina» o «Diferencias» (lo negro es igual; lo que brilla, cambia). Rueda del ratón para ampliar, arrastrar para moverte, flechas para pasar.

## Vista previa
Deja el ratón encima de una miniatura, en cualquier apartado (también en el mapa):
- **Foto**: se ve en grande.
- **Vídeo**: se reproduce sin sonido, con una tira de 12 momentos debajo.
- **Documento**: PDF, textos, CSV, Word, Excel, PowerPoint, OpenDocument y lo que hay dentro de un ZIP o APK. De los de Office se ve el contenido, sin el diseño.

Pulsa para abrirlo en grande: el vídeo con sonido y la tira para saltar a un momento, el PDF con todas sus páginas, los audios para escucharlos. Al comparar dos vídeos, «Reproducir los dos a la vez» los lleva sincronizados. La vista previa se apaga con el botón de la izquierda.

Para los vídeos usa **ffmpeg** si lo encuentra. Con él se ven también AVI, MKV, WMV… y sale la tira de momentos. Cómo ponerlo: [INSTALAR.md](INSTALAR.md#3-ffmpeg-opcional).

**Sin vista previa:** `.doc`, `.xls` y `.ppt` antiguos, RAR, 7Z y lo que tenga contraseña.

## Las copias de seguridad
Arrastra **juntas** encima del `.bat` la carpeta y su copia (pueden estar en discos distintos).
- «¿Puedo quitar esta copia?»: **Sí** = todo está en el otro sitio; **Casi** = está, pero alguna en peor calidad; **No** = te enseña las que faltan. Si dos carpetas son copia una de otra, quita **solo una**.
- «Sin copia»: las fotos que perderías si falla ese disco.

## Buscar en las capturas
En «Texto de las capturas», pulsa «Leer las capturas». Lo hace el lector de Windows, sin Internet. Con miles de capturas tarda unos minutos; se puede parar y seguir otro día. Después busca cualquier palabra, o pulsa «Con importes», «Con teléfonos» o «Con enlaces».
El texto queda en `indice\textos.json`. **Puede contener conversaciones y claves**: si compartes el PC, usa «Olvidar los textos».

## Descartar un grupo
«No son repetidas: no lo enseñes más» lo quita para siempre. Se recuperan con «Ver las descartadas». Las marcas y los descartes se recuerdan de una vez para otra.

## Borrar (siempre tú)
Marca «Me sobra» para llevar la cuenta, pulsa «Ver en su carpeta» y bórralo ahí: va a la Papelera de Windows. Al volver al visor aparece como «Ya no está». «Guardar la lista» y «Guardar en Excel» te dan la relación de ficheros.

## Límites
- HEIC (iPhone) y RAW: solo copias idénticas.
- La propuesta de «Quédate esta» es una sugerencia (más resolución, fecha, menos comprimida, carpeta original).
- Guarda un índice en `indice\` (unos 5 MB por cada 1.000 fotos) para ir más rápido. Se puede borrar.
- El `.bat` lleva dentro la ruta del programa. Si mueves la carpeta, vuelve a lanzar `instalar.bat`.
