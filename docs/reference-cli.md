# Referencias y plantillas — prototipo integrado por CLI

Python 3.10+, FFmpeg y FFprobe. No usa red, claves ni modelos de IA. La base SQLite se guarda, por defecto, fuera del repositorio en el directorio personal. Ejecutar desde la raíz del repositorio.

```powershell
py integrations/references.py analyze "C:\\videos\\clip-propio.mp4" --title "Prueba de combate" --permission own
py integrations/references.py link "https://example.com/video" --title "Referencia para revisar"
py integrations/references.py search "combate"
py integrations/references.py remember lighting "Luz violeta lateral, sombras suaves"
py integrations/references.py storyboard "Transformación de un personaje original" --template transformation --model Wan
py -m unittest discover -s integrations -p test_references.py
```

La URL del ejemplo solo se registra; no se visita ni se afirma que se vio. La opción analyze requiere material propio, autorizado o de dominio público y acepta clips locales de hasta 120 segundos. Registra estimaciones de corte duro, tamaños y tiempos de planos, RGB y luminancia promedio (muestras de fotogramas a 2 Hz), y cambio entre fotogramas. Esta última métrica no identifica movimientos de cámara, personajes, emociones, objetos ni VFX. Los cortes suaves pueden pasar desapercibidos. No copia el archivo ni almacena su ruta. Los datos se almacenan localmente y no se suben a GitHub.

Las plantillas originales son hero, transformation, battle, trailer, anime, short y social. Devuelven un storyboard JSON editable con intenciones, tiempos objetivo, cámara, prompts y preferencias recordadas. Son plantillas deterministas, no comprensión semántica multimodal. Antigravity debe integrar las acciones en el editor y añadir análisis multimodal real y búsqueda permitida cuando exista acceso. NOXY puede corregir las preferencias mediante la interfaz; no implica entrenar pesos de modelos.

Usar una base privada por usuario; para probar, pasar --db seguido de un archivo temporal antes del subcomando. No hacer commits de bases, material audiovisual ni fichas privadas.
