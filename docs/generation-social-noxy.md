# Atlas Motion — generación, publicación y control por NOXY

## Tres entradas al mismo editor

1. Generar video mediante un proveedor o motor real: texto a video, imagen a video, animación de personajes. El resultado debe ser un MP4 reproducible, con referencia al motor utilizado. Un perfil de prompt no cuenta como generación comprobada.
2. Importar videos existentes, grabaciones de videojuegos y cinemáticas de Godot/Blender. Editarlos, mejorar imagen y audio, y exportarlos.
3. Publicar directamente videos generados o importados, incluso sin editar, si cumplen los requisitos de la plataforma.

## Control por NOXY

Implementar una interfaz local autenticada o un puente IPC con operaciones versionadas: crear proyecto, importar medios, solicitar generación, consultar estado, solicitar edición/exportación, preparar publicación, programar publicación, cancelar trabajo y consultar resultado. El contrato debe permitir a NOXY operar Atlas Motion sin simular clics rutinarios; mantener ambos productos independientes. No ejecutar órdenes arbitrarias ni exponer archivos fuera del proyecto autorizado.

Cada trabajo conserva un identificador, tipo, estado, progreso, dependencias, referencias a archivos locales autorizados, errores y resultados verificables. La ejecución debe ser persistente y recuperable tras reiniciar. Usar un presupuesto de costo permitido explícitamente, cero por defecto; ninguna transición debe cambiar automáticamente a un proveedor pago.

## Redes sociales

Conectar cuentas con autorización oficial. Configurar destino, título, descripción, hashtags, privacidad y fecha de publicación por cuenta. Modo manual y modo automático habilitable por el usuario, con pausa y cancelación. Los trabajos automáticos se ejecutan solamente dentro de la política de publicación previamente autorizada y con el servicio ejecutándose. Registrar un identificador de publicación confirmado por el proveedor, evitar duplicados y tratar una respuesta ambigua como pendiente de reconciliación. No confundir preparar/exportar con publicar. Guardar credenciales fuera del repositorio.

## Criterios de aceptación

- Generar al menos un video real desde texto o imagen mediante un motor disponible sin cobros no autorizados.
- Importar un MP4 existente y exportar una versión preparada para redes; permitir también publicación directa del original válido.
- Demostrar con pruebas de integración una solicitud NOXY que crea o importa un video y prepara una publicación.
- Verificar publicación real únicamente tras autorización de la cuenta y configuración de la política de publicación. Si no hay acceso, mostrar claramente el estado pendiente y probar con adaptadores simulados.
- No condicionar estas primeras pruebas a completar el objetivo de 100 herramientas. Mantener la auditoría e instalación como una línea de trabajo paralela.
