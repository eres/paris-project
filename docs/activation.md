# Activación del servicio diario en macOS

Para la instalación existente de Notre Paris, abre Activar.command desde Finder. Usa el entorno Python del servicio anterior. No borres ese entorno. La prueba real con MLX ocurre antes de sustituir el LaunchAgent. No ejecutes en paralelo el antiguo script watchdog-install.sh. El agente nuevo utiliza daily.py.

La conexión de Notion de ChatGPT sirve para el trabajo interactivo. Para el servicio local crea una integración interna en https://www.notion.so/profile/integrations con lectura, inserción y actualización de contenido. En Notes, añade la conexión desde el menú de la página. Ejecuta Activar.command e introduce la clave sólo cuando la pida el Llavero. Si omites este paso, la traducción y el mapa siguen funcionando. Los trabajos sin publicar quedan pendientes mientras el original no cambie. Para sustituir una clave inválida, actualiza la contraseña de NotreParis.Notion en el Llavero.

El primer inventario reconoce traducciones existentes. Para encargar una revisión cambia a Ready-for-review. Para traducir, cambia a Done. Un cambio de texto en una nota que sigue en Done actualiza el mapa sin lanzar la traducción. Para volver a traducir, guarda Draft, espera un ciclo de lectura y vuelve a Done. El lector consulta la bóveda cada dos segundos entre trabajos. Durante una inferencia larga, espera a que termine antes de hacer la segunda transición.

El mapa local se abre en 10 Literary Map/Vasos/Vasos comunicantes. Las variantes francesas sólo cambian de lugar si ambas huellas coinciden con el inventario privado verificado. Quedan en 08 Archive/Variantes FR y se respaldan fuera de la bóveda. Sin inventario verificado el instalador omite ese paso. Ningún texto pasa a Git.

Estado, copias y registro rotativo viven en ~/Library/Application Support/NotreParis bajo la carpeta específica de la bóveda. Los errores del proceso también se registran en ~/Library/Logs/NotreParis. Conserva la configuración anterior que indica el instalador. Si el inicio falla, se restablece automáticamente. La revisión editorial conserva la dependencia de OPENAI_API_KEY del proyecto anterior. Ninguna clave de la sesión interactiva se transfiere al servicio.

Las pruebas de Notion usan dobles de prueba. Al activar, se comprueba lectura de la página real. Después del primer Done nuevo, verifica la entrada correspondiente en Notion y el registro. Si cambia la versión publicada fuera del servicio, éste detiene la actualización de esa nota y registra el conflicto.
