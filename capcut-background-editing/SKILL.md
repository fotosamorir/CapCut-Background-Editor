---
name: capcut-background-editing
description: Edita proyectos locales de CapCut en macOS mediante su JSON nativo, con la aplicación cerrada. Úsalo para montaje, audio, subtítulos y keyframes de proyectos editables existentes.
---

# CapCut Background Editing

Edita configuraciones nativas de proyectos existentes. Mantén las preferencias del usuario y el brief de la pieza; no impongas una marca, idioma, zona horaria o estilo personal. Si el proyecto está cifrado o tiene un esquema desconocido, detén la escritura.

## Preparar

- Localiza esta carpeta y usa rutas absolutas para invocar sus scripts. No supongas que el directorio de trabajo es el del skill.
- Lee `.local/config.json` para localizar el Python aislado, FFmpeg y el modelo. Si falta, ejecuta la instalación descrita en el README de la distribución. Los helpers de inspección y validación solo requieren Python 3.12.
- Obtén del usuario o del proyecto su ubicación real. Una ubicación habitual en macOS es `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`; compruébala, no la fijes en código reutilizable. Resuelve `Timelines/project.json` y `main_timeline_id`.
- Si existe una ficha del cliente, lee solo esa ficha. Para crear una, usa [brands/_plantilla.md](brands/_plantilla.md), guardando la ficha completada fuera del repositorio compartido. El brief actual prevalece sobre la ficha.
- Usa `scripts/inspect_draft.py` para resúmenes de hasta 4.000 caracteres o campos concretos. Evita volcar transcripciones o proyectos completos al chat.

## Editar y comprobar

1. Comprueba esquema, versión, FPS, duración, medios, fuentes y recursos usados, incluidos compuestos anidados. Conserva IDs y campos ajenos al encargo; no reconstruyas todo para corregir un detalle.
2. Lee [references/native-draft.md](references/native-draft.md) en las secciones pertinentes para tiempos, subtítulos, audio, keyframes e instalación. Construye candidatos separados y registra hashes SHA-256 de los originales.
3. Para cortes por contenido, usa `scripts/transcribe.py` con fuentes y rangos necesarios. Los tokens no sustituyen una revisión acústica. Conserva mapas de voz e imagen independientes con igual cobertura si hay B-roll. No repitas ASR para un cambio de estilo.
4. Valida el candidato con `scripts/validate_native_draft.py`. Esta comprobación no prueba conservación semántica, compatibilidad de todos los efectos, disponibilidad de recursos remotos ni render. Añade comprobaciones específicas del cambio y compara los campos preservados.
5. Instala solo configuraciones afectadas con `scripts/config_transaction.py`, un plan revisado, CapCut cerrado y verificadores que fallen ante inconsistencias. No termines procesos del usuario. Este instalador admite candidatos JSON: conserva `draft_settings` INI sin modificar.
6. Comprueba las copias activas y metadatos instalados. Un proxy externo acotado puede servir de evidencia, pero no certifica el motor de CapCut. Entrega ubicación, cambios, comprobaciones y límites materiales.

## Medios y disco

Referencia los originales donde están; no los muevas ni dupliques para editar. Genera cada derivado necesario una vez en su ubicación definitiva si quedará enlazado. Comprueba espacio, duración, muestras, tamaño y timeout antes de crear temporales; límpialos mediante un manifiesto y `try/finally`. No uses relleno de audio ilimitado. No borres cachés o respaldos ajenos. Si una reversión falla, recupera primero y conserva la última configuración recuperable.

## Aprendizajes

Incorpora correcciones técnicas comprobadas a la regla o helper pertinente y valida su comportamiento con datos sintéticos. Mantén decisiones de marca, rutas de medios, guiones y evidencias de clientes en documentación privada. Cuando un aprendizaje modifique esta instalación, pregunta al usuario si quiere respaldarlo como una nueva versión en GitHub y espera su confirmación. Para el respaldo autorizado, sigue el procedimiento del repositorio: generaliza el cambio, revisa privacidad y pruebas, y registra una versión. No sincronices automáticamente carpetas privadas enteras ni publiques por una autorización de una versión anterior.
