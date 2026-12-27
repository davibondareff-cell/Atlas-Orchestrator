# Atlas Motion · integración del editor

## Alcance de AM-002

Integrar el selector de integrations/video.html en el panel de creación del mismo editor de Atlas Motion. Mantener un solo proyecto abierto y una única fuente de datos para el prompt, el modo y el modelo. La página funciona de manera autónoma para probar el intercambio local. Incorporar sus controles y lógica en el editor sin lanzar otro programa. Mantener el código y los recursos privados en el proyecto de escritorio.

La inspección de AO-002 encontró PromptAtlas con Next.js App Router, acciones de servidor y sin rutas de API configuradas. La versión de PromptLab con generador también permite exportar TXT. Usar el intercambio local como primera integración compatible con las dos variantes. Detectar qué versión está abierta antes de añadir una acción de exportación a la aplicación de origen.

## Intercambio validado

- PromptAtlas entrega un objeto con aiPlatform y promptText. PromptLab guarda model, mode y output. Importar un único registro por operación. Para TXT, reconocer la línea de destino de la plantilla cuando exista. Conservar el texto editable.
- El proyecto exportado contiene schema igual a atlas-motion/video@1, mode (video, animacion o cinematica), model, sourceModel, promptText, motion y render igual a external. Conservar sourceModel al normalizar alias. El JSON de intercambio contiene texto, sin tokens ni archivos multimedia.
- Runway Gen-3 se reconoce como Runway sin fijar una versión de API. Universal conserva destinos desconocidos o de imagen para que el usuario elija su perfil de video. FLUX, Gemini / Imagen, Stable Diffusion y DALL-E 3 pertenecen al paso de imagen inicial.
- Para Midjourney indicar imagen inicial y movimiento suave o intenso. Fuente técnica https://docs.midjourney.com/hc/en-us/articles/37460773864589-Video
- La primera versión prepara prompts. Un proveedor de render se habilita solo después de verificar acceso, costo autorizado y una prueba con salida reproducible. Separar perfiles, adaptadores de proveedores y exportación local con FFmpeg. No enviar contenido sin acción de la persona usuaria.

## Diseño y recursos

Panel negro metalizado con reflejos suaves, selector visible junto al prompt y opciones adicionales según el perfil. En móvil apilar controles sin desplazamiento horizontal. Cargar recursos al usarlos, limitar el procesamiento local a un trabajo simultáneo y usar previsualizaciones de baja resolución. Verificar espacio antes de crear archivos temporales. Evitar instalar pesos de modelos en el equipo de desarrollo con recursos limitados.

## Prueba de aceptación en Windows

1. Ejecutar node integrations/video.test.cjs. Abrir el panel en el editor y probar teclado, tamaño móvil y escritorio.
2. Importar un objeto con aiPlatform igual a Runway Gen-3 y promptText igual a Travelling lateral. Confirmar la normalización y el texto.
3. Abrir un TXT exportado por PromptLab, elegir Midjourney, activar movimiento suave y exportar. Reabrir el JSON y confirmar que el parámetro aparece una sola vez. Cambiar a Kling y comprobar que se retira el ajuste del selector.
4. Probar archivos dañados sin perder el trabajo previo. Validar copia y descarga en un navegador real. Registrar evidencia sin datos privados.
5. Verificar que preparar el prompt no dispara solicitudes a proveedores. Reportar por separado las pruebas reales de render y cualquier limitación de acceso.
