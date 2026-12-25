## Limitación en CI y Runboat

Este módulo no podrá generar archivos `.dec` o `.pdf` en entornos
ejecutados desde Runboat, debido a que la instalación de la librería
`ttf-mscorefonts-installer` requiere la aceptación de una licencia, lo
cual no es posible automatizar en dicho entorno.

Se puede consultar el informe del problema en el siguiente enlace:
https://github.com/OCA/oca-ci/issues/94

Para verificar la funcionalidad completa del módulo, hay que realizar
las pruebas localmente siguiendo las instrucciones indicadas en el
apartado de instalación.

## Programa de ayuda por ejercicio

La ATC publica un programa de ayuda por ejercicio, con su propia URL de
descarga. El módulo trae el del ejercicio 2025
(`ATC_JAR_URL["415"]`) y rechaza generar declaraciones de otros
ejercicios. Al cambiar de ejercicio habrá que actualizar la URL y el
ejercicio esperado.
