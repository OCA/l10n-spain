## Configuración de Java
En caso de problemas de memoria durante el uso de `Java`, se pueden modificar los parámetros por defecto creando o ajustando el parámetro del sistema `l10n_es_atc.java_parameters`

## Verificación del fichero JAR
El fichero `.jar` que genera cada modelo se descarga de la web oficial de la ATC y se ejecuta en el servidor. Por seguridad, el módulo guarda el hash SHA-256 de lo descargado en el parámetro del sistema `l10n_es_atc.jar_sha256.<nombre_del_jar>` (por ejemplo `l10n_es_atc.jar_sha256.pa-mod420.jar`) y solo ejecuta un JAR cacheado si su contenido coincide con ese hash.

Este parámetro se gestiona de forma automática: se escribe tras cada descarga oficial correcta. No es necesario configurarlo a mano. Si se elimina, el módulo volverá a descargar el JAR de la web de la ATC y recalculará el hash en el siguiente uso.
