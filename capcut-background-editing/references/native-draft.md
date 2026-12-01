# Referencia técnica por secciones

Leer solo el bloque requerido. Esquemas observados con `version=360000` y `new_version=195.0.0` o `197.0.0`; inspeccionar cada proyecto antes de reutilizarlos. Son observaciones del formato, no una garantía para toda versión de CapCut.

## Herramientas

Usar el Python, FFmpeg y modelo de `.local/config.json`, creado por el instalador de esta distribución. No depender de rutas de otra computadora. El runtime incluye ONNX ASR/Runtime, NumPy, Hugging Face Hub y Pillow. FFprobe es opcional: localizarlo en PATH o en los recursos de CapCut si se necesita. Comprobar filtros/codecs del binario real y disponibilidad de fuentes elegidas por el usuario.

## Estructura y tiempo

`tracks[].segments[]`: `id`, `material_id`, `source_timerange`, `target_timerange`, `extra_material_refs`, `clip`, volumen. Resolver materiales y dependencias; conservar IDs de proyecto/línea y generar IDs únicos nuevos. No eliminar compuestos, grupos, velocidades, animaciones o efectos para pasar el validador.

Rangos: microsegundos. Extremos en cuadros: `round(frame * 1_000_000 / fps)`; duración = diferencia de extremos. Palabras de subtítulo: milisegundos relativos a su subtítulo. Velocidades distintas de 1 requieren mapear fuente/destino explícitamente. Mapas de voz e imagen pueden usar fuentes distintas con B-roll, pero deben cubrir el destino y mostrar el producto correcto. Silenciar imagen cuando hay diálogo separado.

## ASR

Solo para cortes por contenido o subtítulos nuevos. Usar `scripts/transcribe.py` con el Python del runtime, ruta de fuente, `--start`, `--duration` (máximo 20 segundos) y `--output`. El helper extrae WAV PCM16 mono 16 kHz acotado, reconoce con ONNX en CPU y borra el temporal. Para una fuente larga, seleccionar varios rangos, sumar el desplazamiento de origen a los tiempos y revisar las uniones. El proceso de reconocimiento tiene timeout de 180 segundos por rango. El JSON de salida conserva tokens/timestamps; no es automáticamente un archivo SRT ni una segmentación editorial.

El modelo público y sus paquetes se descargan durante la instalación. Para reutilizar un modelo existente, pasar `--model-dir` al instalador; no buscar ni descargar modelos adicionales durante una edición si ya hay uno funcional.

Guardar texto/tokens/tiempos original y corrección en archivos pequeños; consultar solo fragmentos. ASR no fija cortes acústicos: puntuación tardía, palabras unidas y selección por punto medio pueden omitir voz conservada. Comprobar onda/escucha/recorte, nombres y CTA; no fabricar palabras del guion. A velocidad `atempo=s`, tiempo original = `offset + t*s`. No repetir ASR ni regenerar correcciones manuales sin necesidad.

## Audio y proxy

Procesar originales, nunca el WAV ASR. Ajustar limpieza a cada voz; no duplicar tratamientos. Un efecto nativo observado usa material `realtime_denoise` con `is_denoise`, `denoise_mode`, `denoise_rate`, `path`, `sami_name`, `sami_type`, `sami_version`; su presencia no prueba que se haya renderizado.

Crear derivados nuevos una sola vez donde quedarán enlazados; música/SFX existentes por ruta absoluta, sin copiarlos a Resources. Comprobar disponibilidad futura de la ruta; si solo existe caché inestable, explicarlo y obtener una fuente estable sin duplicarla silenciosamente.

Para mezcla/proxy: `N=round(duración*48000)`, entradas limitadas, timeout y buffer N muestras (bloques en piezas largas), volumen/fundidos nativos, pico <1. PCM24 estéreo: tamaño ≤ `N*2*3 + cabecera`. No usar `apad` sin límite efectivo: un caso produjo 55 GB. Comprobar disco/tamaño durante ejecución y limpiar solo temporales propios no enlazados al acabar, incluso en fallo recuperado. Preferir tuberías si evitan WAV intermedios. Para archivos temporales usar directorio exclusivo y `try/finally`; registrar ruta antes de generarlos.

Proxy debe reflejar candidato/hash reales; comprobar cuadros, muestras, FPS, duración, mezcla y texto. `loudnorm input_*` es medición real; `output_*` puede ser hipotético. Un proxy externo no certifica exportación/render de CapCut.

## Subtítulos

Material observado `type: subtitle`; `content` y `base_content` contienen JSON serializado `text/styles`. Palabras: arrays `text`, `start_time`, `end_time`, concatenados exactamente al texto visible, incluidos espacios/saltos. Tiempos dentro del subtítulo, sin solapamientos no intencionales; frases legibles y nombres completos.

`styles[].range`: inicio/longitud UTF-16. Fuente en `font_path` y `content.styles[].font.path`; fuentes locales observadas con `font_source_platform:0`, `fonts:[]`, ID de recurso vacío. Coherencia de `font_size`, `styles[].size`, `base_content` y estilos. Segmento con `source_timerange:null` y rango destino. Centro exacto solo cuando se pide: `clip.transform={x:0,y:0}`, `alignment=1`. Familia, tamaño y posición los decide marca/brief; comprobar zonas seguras y rostro/producto.

## Keyframes

Canal `segment.common_keyframes`: `id`, `material_id:""`, `property_type`, `keyframe_list`. Punto: `id`, `time_offset`, `values:[valor]`, `curveType:"Line"`, `left_control/right_control:{x:0,y:0}`, `string_value:""`, `graphID:""`.

El reloj observado es el de **fuente**: a velocidad 1, `time_offset=source_timerange.start+tiempo_local` en microsegundos; comprobar otras velocidades. Escala uniforme: `uniform_scale.on:true`, `KFTypeScaleX` y valores finales coherentes en `clip.scale.x/y`. Posición: `KFTypePositionX/Y`, normalizada como `clip.transform`. No inventar ScaleY. Comprobar bordes durante el zoom/pan. Proxy aproxima pan con `x=(iw-ow)/2-position_x*W/2`, `y=(ih-oh)/2+position_y*H/2`; no garantiza equivalencia visual.

## Instalación

Determinar `main_timeline_id` en `Timelines/project.json`. Sincronizar solo archivos que realmente use la versión:

| Configuración | Campos observados |
| --- | --- |
| `draft_info.json` y `Timelines/<ID>/draft_info.json` | Línea activa, materiales, duración; comprobar si ambas deben ser idénticas |
| `draft_meta_info.json` | `tm_duration`, `tm_draft_modified`, `draft_fold_path` si está desactualizado |
| `Timelines/project.json` | `update_time` y fecha de línea correspondiente |
| `draft_settings` | `draft_last_edit_time` en segundos |
| `common_attachment/attachment_id_mapping.json` | `short_id`→UUID de segmentos, `next_index` |
| `../root_meta_info.json` | Solo entrada de `all_draft_store` con `draft_id` objetivo |

`tm_*` y fechas observadas de `Timelines/project.json`: Unix microsegundos. Conservar otras líneas/proyectos y `.bak` del editor. Respaldo **solo de los archivos anteriores que se modificarán**, jamás de carpetas o medios. Preparar candidatos desde el estado actual; comparar semánticamente campos ajenos al cambio y hash de línea base.

Ejecutar `python3 -B scripts/config_transaction.py <plan.json>`. Plan (rutas absolutas):

```json
{"changes":[{"target":"/proyecto/draft_info.json","candidate":"/trabajo/draft_info.json","sha256":"HASH_DEL_ORIGINAL"}],"validate":[["python3","-B","/skill/scripts/validate_native_draft.py","/proyecto/draft_info.json","--report","/trabajo/installed-validation.json"]],"report":"/trabajo/install-report.json"}
```

Incluir todas las configuraciones afectadas y validaciones de copias/metadatos/rutas definitivas, no solo el draft raíz. El validador estructural por sí solo no comprueba coherencia global ni campos preservados; añadir un verificador específico a `validate`. Cada comando es un array, sin shell. Ejecutar validación de candidatos antes.

El instalador comprueba CapCut cerrado, hashes y nombres de configuración permitidos; respalda bytes/configuración en temporal exclusivo, escribe con `fsync/os.replace` por archivo, ejecuta validaciones y verifica hashes finales. No hay atomicidad conjunta. Ante fallo revierte solo lo escrito si no hubo cambios externos; elimina sus respaldos al finalizar correctamente o revertir. Si hay conflicto/reversión fallida, conserva configuraciones para recuperación y reporta tarea pendiente. SIGKILL/apagado puede dejar ese temporal: recuperar desde el manifiesto antes de limpiar. No borrar por comodines.

Si cambian hashes antes de instalar, no eludir guardas: comparar estado nuevo y rebasar candidatos preservando cambios; tomar nueva línea base. Mantener hash realmente renderizado y hash instalado con explicación si solo cambiaron metadatos. El reporte guarda hashes, no copias del proyecto. No ejecutar instaladores de casos antiguos: tienen rutas/cortes fijos y políticas de copiado obsoletas.

## Excepciones del formato

- Algunos efectos nativos guardan una ruta a directorio con `config.json` y recursos, mientras el validador genérico espera un archivo regular. Verificar ese directorio explícitamente; si se valida una representación temporal que omite esa ruta, dejar constancia del alcance. No modificar la referencia real instalada para ocultar el error.
- Puede haber materiales duplicados con el mismo ID y contenido idéntico. Comparar todos sus campos antes de validar una representación temporal deduplicada. Si difieren, resolver la inconsistencia antes de instalar. Mantener el proyecto real sin alteraciones ajenas al encargo.
- `draft_settings` puede ser INI. El instalador de esta distribución solo admite JSON; conservar ese archivo sin modificar. No convertirlo para sortear la comprobación.
- El validador no recorre exhaustivamente todos los esquemas de compuestos ni demuestra conservación semántica, curvas de velocidad o apariencia. Revisar dependencias anidadas y diferencias concretas del encargo.
