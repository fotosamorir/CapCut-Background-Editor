# CapCut Background Editing

Skill para que Codex edite proyectos existentes de CapCut por sus configuraciones JSON nativas en macOS, manteniendo la aplicación cerrada. Incluye inspección, validación, instalación con reversión y transcripción local por rangos. El agente construye las ediciones según el brief; no es una aplicación de montaje automático ni un exportador del motor de CapCut.

## Instalar desde una descarga

Requisitos previos: macOS, Python 3.12 instalado desde https://www.python.org/downloads/macos/, Codex y CapCut. Reserva al menos 3 GiB de espacio libre e internet para la instalación. No se ha validado este flujo nativo en Windows o Linux.

1. Descarga y descomprime el [ZIP de la rama principal](https://github.com/fotosamorir/CapCut-Background-Editor/archive/refs/heads/main.zip) o una versión publicada del repositorio.
2. Abre Terminal en la carpeta que contiene `install.py`.
3. Revisa las ubicaciones y después instala:

```sh
python3.12 install.py --dry-run
python3.12 install.py
```

El instalador crea un entorno virtual independiente, instala paquetes desde PyPI, descarga FFmpeg con `imageio-ffmpeg` y obtiene un modelo público ONNX int8 de Parakeet v3 desde Hugging Face. No requiere entornos de otros chats, aplicaciones de subtitulado ni modelos previamente instalados. No descarga medios, música o fuentes de clientes. No instala Python, Codex o CapCut.

Instala el skill en `${CODEX_HOME:-~/.codex}/skills/capcut-background-editing` y los paquetes/modelos en `~/Library/Application Support/capcut-background-editing/0.1.0`. Si ya existe el skill o el runtime, se detiene sin reemplazarlos. Los fallos conservan descargas parciales e indican su ubicación; para reintentar usa una ubicación nueva con `--runtime-root` o retira únicamente la instalación fallida tras revisarla.

`--skill-home` y `--runtime-root` permiten una instalación aislada. `--model-dir` permite reutilizar un modelo ONNX TDT int8 existente con los cinco archivos esperados, sin otra descarga. Reinicia Codex y solicita una edición con `$capcut-background-editing`, indicando la ruta del proyecto y el brief.

## Comprobar y transcribir

Lee el campo `python` de `capcut-background-editing/.local/config.json` en la copia instalada. Usa ese ejecutable, llamado `PYTHON_DEL_RUNTIME` en los ejemplos siguientes, y la ruta real del skill instalado:

```sh
"PYTHON_DEL_RUNTIME" -B "/ruta/al/skill/scripts/runtime.py" doctor --verify-model
"PYTHON_DEL_RUNTIME" -B "/ruta/al/skill/scripts/transcribe.py" "/ruta/al/video.mov" --start 12 --duration 20 --output "/ruta/de/trabajo/tokens.json"
```

ASR conserva tokens y tiempos originales del fragmento; suma el desplazamiento de origen indicado en el comando para mapearlos al video. Procesa piezas de hasta 20 segundos por llamada; para una fuente larga, selecciona rangos y revisa sus uniones. Los temporales de audio se eliminan al salir. El reconocimiento tiene timeout y no sobrescribe resultados existentes. El contenido se procesa localmente; la instalación solo descarga dependencias y modelo.

FFmpeg permite extraer y procesar audio/video. Si una tarea necesita FFprobe, descúbrelo en `PATH` o en los recursos de la instalación de CapCut y comprueba su disponibilidad; este paquete no incluye FFprobe. Las capacidades de filtros y codecs deben comprobarse en el binario instalado.

## Personalización y límites

Conserva `brands/_plantilla.md` como plantilla vacía. Guarda fichas completadas y recursos de cada cliente fuera de la copia compartida. No vienen fuentes comerciales, canciones, medios, presets personales, proyectos ni referencias de clientes.

Los formatos nativos cambian entre versiones. Comprueba el esquema de cada proyecto; no se garantiza compatibilidad universal. `draft_settings` INI no se instala con el helper JSON. Los verificadores estructurales tienen límites, especialmente compuestos, efectos de directorio y IDs duplicados. No alteres proyectos para ocultar errores del verificador.

No hay exportación nativa incluida: comprueba el resultado final en CapCut cuando corresponda. El modelo público no es una copia del modelo particular de ningún usuario; su precisión y puntuación pueden diferir.

## Dependencias y atribución

- [onnx-asr 0.12.0](https://pypi.org/project/onnx-asr/0.12.0/), extras CPU y Hub; ONNX Runtime, NumPy y Hugging Face Hub se resuelven como dependencias. Se guarda `installed-packages.txt` con las versiones realmente instaladas. No se ofrece un lock transitivo idéntico entre arquitecturas.
- [imageio-ffmpeg 0.8.2](https://pypi.org/project/imageio-ffmpeg/0.8.2/) incluye un ejecutable FFmpeg en sus wheels compatibles; sus componentes mantienen sus respectivas licencias.
- Pillow se instala para trabajar con imágenes y tipografía en proxies, sin fuentes incluidas.
- [Parakeet TDT 0.6B v3 de NVIDIA](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), conversión ONNX de [Ivan Stupakov](https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx), CC BY 4.0. Se descarga sin modificar el conjunto int8 de la revisión `8f23f0c03c8761650bdb5b40aaf3e40d2c15f1ce`. No se redistribuyen los pesos en este repositorio. El runtime registra hashes de los archivos descargados.

## Desarrollo y desinstalación

```sh
python3.12 -B -m unittest discover -s tests -v
python3.12 -B check_release.py
```

Las pruebas usan configuraciones sintéticas y directorios temporales, sin proyectos reales. Consulta `CONTRIBUTING.md` para mantener la copia pública. Desinstala retirando solo la carpeta de skill y el runtime indicados por tu instalación; conserva antes cualquier ficha o archivo propio que hayas añadido. Actualizar no debe reemplazar una instalación existente silenciosamente: conserva su carpeta anterior y runtime para poder volver atrás.

GitHub Actions ejecuta además una instalación limpia en un runner macOS, comprueba los hashes del modelo y reconoce un segundo de silencio generado para la prueba. Ese resultado comprueba instalación/carga y API, no precisión con voz real, decisiones editoriales ni render de CapCut. Consulta el estado del commit en la pestaña Actions antes de instalar una nueva revisión. Cuando un aprendizaje modifica el skill personal, el agente debe preguntar si se respalda como una nueva versión y esperar confirmación. No hay publicación automática ni un observador permanente instalado en ningún Mac.
