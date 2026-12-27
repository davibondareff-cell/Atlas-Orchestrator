# Atlas Motion — ampliación audiovisual para videojuegos

## Trabajo paralelo

Antigravity ejecuta AM-CINE-002 y AM-002 desde Windows. GPT implementa AM-CINE-001 y continúa la auditoría AM-003. Leer queue.json antes de cada claim. No instalar dos veces una herramienta: registrar versión y evidencia de ejecución en TOOL_REGISTRY.json. AM-CINE-002 no depende de terminar la auditoría de 100 candidatos.

## Prioridades de instalación

Reutilizar FFmpeg, FFprobe, Python, uv, Blender y Godot si ya están instalados. Comprobar las rutas y versiones en la PC. Usar Python 3.12 aislado para las herramientas compatibles. No llenar el disco: medir espacio y tamaño real de cada instalación, instalar por lotes y no bajar pesos de IA hasta disponer de recursos y licencia. Mantener las aplicaciones de escritorio y los recursos privados fuera de este repositorio público.

| Área | Repositorio candidato | Prueba |
|---|---|---|
| Montaje / color / estabilización / audio | https://github.com/FFmpeg/FFmpeg | Reusar binario existente, comprobar filtros y render MP4 |
| Detección de escenas | https://github.com/Breakthrough/PySceneDetect | Detectar corte entre dos planos sintéticos |
| Análisis, seguimiento y transformación 2D | https://github.com/opencv/opencv | Detectar movimiento en un pequeño clip |
| Procesamiento Python | https://github.com/PyAV-Org/PyAV | Leer y escribir un clip de prueba |
| Montaje programático | https://github.com/Zulko/moviepy | Concatenar dos clips |
| Intercambio de timeline | https://github.com/AcademySoftwareFoundation/OpenTimelineIO | Ida y vuelta de un timeline |
| Color | https://github.com/AcademySoftwareFoundation/OpenColorIO | Cargar una configuración y transformar colores |
| Subtítulos | https://github.com/tkarabela/pysubs2 | Convertir SRT a ASS y preservar tiempos |
| Inspección | https://github.com/MediaArea/MediaInfo | Leer metadatos de un MP4 |
| Editor | https://github.com/mltframework/shotcut | Evaluar compatibilidad, tamaño y exportación |
| Subtítulos de escritorio | https://github.com/SubtitleEdit/subtitleedit | Abrir y exportar un SRT |
| Procesamiento avanzado | https://github.com/vapoursynth/vapoursynth | Evaluar viabilidad; procesar un clip si procede |
| Cámara con datos giroscópicos | https://github.com/gyroflow/gyroflow | Evaluar solo para fuentes con datos adecuados |
| Rigs de cámara y perspectivas 3D | https://github.com/blender/blender | Reusar instalación y probar cámaras sobre una escena sintética |
| Captura de gameplay | https://github.com/obsproject/obs-studio | Captura breve, si hay recursos |
| Voz a subtítulos | https://github.com/SYSTRAN/faster-whisper | Evaluar CPU y RAM, modelo pequeño solo si viable |
| Restauración visual por IA | https://github.com/xinntao/Real-ESRGAN | Evaluar ejecución remota o GPU compatible |
| Interpolación por IA | https://github.com/hzwer/ECCV2022-RIFE | Evaluar ejecución remota o GPU compatible |
| Profundidad | https://github.com/DepthAnything/Depth-Anything-V2 | Revisar licencias de pesos y recursos |
| Animación de rostro | https://github.com/KwaiVGI/LivePortrait | Evaluar ejecución remota o GPU compatible |
| Publicación social | https://github.com/gitroomhq/postiz-app | Auditar API y despliegue; no levantar una pila pesada en PC pequeña |

Son candidatos, no instalaciones confirmadas. Auditar upstream, licencia de código y pesos, compatibilidad y distribución antes de aplicar. Priorizar las primeras herramientas ligeras y las que ya están presentes. No contabilizar funciones de FFmpeg como herramientas distintas.

## Editor único

- **Cámara y planos**: gran plano general, plano medio, primer plano, contrapicado, cenital, travelling, órbita; duración, objetivo, encuadre y continuidad de personaje. Distinguir reencuadre 2D de nueva perspectiva 3D: para una perspectiva real utilizar la escena de Godot/Blender o un proveedor de generación que lo admita.
- **Storyboard y montaje**: presentación de personaje, transformación, combate, trailer, gameplay, cinemática narrativa; orden y duración de planos, cortes, transiciones, títulos y guion.
- **Imagen y sonido**: estabilización, reducción de ruido, nitidez moderada, color, interpolación opcional, volumen y subtítulos. Preservar el original y evitar deformar rostros, armas y HUD.
- **Redes**: previsualización horizontal, vertical y cuadrada, reencuadre configurable, exportación MP4 y metadatos editables. YouTube, Instagram Reels, TikTok, Facebook Reels. Publicación automática únicamente con conexión oficial, cuenta y política de publicación habilitadas explícitamente. Validar límites de cada API, registrar ID de subida, evitar duplicados, permitir pausa/cancelación, tratar los tokens como secretos. No prometer envío automático si el proveedor no lo autoriza.

Referencias para validar API antes de implementar:
- https://developers.google.com/youtube/v3/docs/videos/insert
- https://developers.facebook.com/docs/instagram-platform/
- https://developers.tiktok.com/doc/content-posting-api-get-started/
- https://developers.facebook.com/docs/video-api/

## Finalización

Integrar todas las funciones en Atlas Motion, probar con clips sintéticos o assets autorizados, publicar evidencias sin datos privados. Mantener las tareas existentes de auditoría e instalación de 100 herramientas. No bloquear el editor esperando la instalación de modelos pesados. Las rutinas de investigación, instalación auditable y pruebas no requieren nuevas aprobaciones; sí las credenciales, cobros, cambios destructivos y consentimientos obligatorios.
