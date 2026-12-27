# Atlas Motion — biblioteca de referencias cinematográficas y skills de NOXY

## Objetivo
Convertir instrucciones naturales y referencias audiovisuales en decisiones de dirección, cámara, ritmo, iluminación, VFX y montaje, con continuidad de personajes, especialmente para videojuegos originales. Evitar prometer comprensión perfecta: el usuario puede corregir las interpretaciones y las correcciones deben quedar guardadas.

## Flujo
1. Buscar referencias por intención creativa (fantasía, trailers, animación, superhéroes, combates, transformaciones, efectos y tipos de corte). Presentar fuentes oficiales y enlaces, con notas generales. No extraer contenido protegido de fuentes externas para entrenar modelos ni descargar música protegida.
2. Analizar clips propios, archivos proporcionados por el usuario y material accesible con autorización. Extraer cortes, duración de planos, movimiento observable, encuadre, paleta, iluminación, ritmo, efectos y composición. Registrar la procedencia y los permisos; si no hay acceso a un video, no afirmar haberlo visto.
3. Crear una ficha de referencia abstracta, editable, sin reconstruir escenas, personajes, assets, música, marcas o diseños distintivos de obras existentes. Usar descriptores técnicos transferibles a proyectos originales.
4. Interpretar la solicitud de NOXY contra una biblioteca de fichas y preferencias. Mantener separados objetivo, sujeto/personaje propio, acción, cámara, ambiente, continuidad, efectos, formato y destino. Resolver datos no críticos mediante preferencias guardadas y marcar supuestos.
5. Convertir esos datos en storyboard y prompts adaptados a los perfiles de Atlas Motion, dirigir generación real y revisar el resultado.
6. Aprender de las correcciones, resultados aceptados y rechazados. Guardar únicamente características permitidas y metadatos útiles en una biblioteca local. Esto es recuperación de conocimientos y memoria de preferencias; no implica ajustar pesos de un modelo.
7. Crear plantillas originales reutilizables: presentación de héroe, transformación, batalla cinematográfica, revelación de escenario, trailer, secuencia dramática, montaje de gameplay y clip social.

## Skills
- Interpretación de intención y resolución de ambigüedades.
- Búsqueda de referencias y verificación de acceso.
- Análisis de planos y continuidad por vídeo.
- Dirección de cámara: escala, altura, ángulo, movimiento y encuadre.
- Dirección de arte: iluminación, contraste, paleta, atmósfera y composición.
- Animación: anticipación, acción, reacción, ritmo y poses.
- VFX: partículas, energía, impactos, capas y composición.
- Montaje: detección de escenas, cortes, transiciones y crescendo narrativo.
- Adaptación de prompts, revisión de coherencia y aprendizaje de preferencias.
- Plantillas de producción y publicación social.

## Implementación
Reutilizar FFmpeg/FFprobe, PySceneDetect, OpenCV y el adaptador de análisis multimodal disponible, cuando el acceso y el costo estén autorizados. Analizar primero clips pequeños y fotogramas seleccionados, sin conservar copias innecesarias. Mantener índices y fichas privados locales, fuera de Git público. Usar búsqueda pública de metadatos y enlaces para referencias externas; procesar audiovisual sólo por vías permitidas. Generar plantillas textuales originales, sin importar clips, melodías, efectos protegidos o personajes de terceros en el resultado.

## Pruebas
- Un clip propio o sintético produce fichas de planos con tiempos y características verificables.
- Una instrucción natural se transforma en storyboard y prompt editable con decisiones explicables.
- Una corrección del usuario modifica preferencias futuras sin cambiar el archivo original.
- Una referencia inaccesible se marca como no analizada.
- La misma ficha se usa en un trailer original y se exporta por el flujo Atlas Motion, con trazabilidad de la tarea y sin publicar automáticamente hasta que exista una política autorizada.
