## Configuración de Java
En caso de problemas de memoria durante el uso de `Java`, se pueden modificar los parámetros por defecto creando o ajustando el parámetro del sistema `l10n_es_atc.java_parameters`

## Verificación del fichero JAR
El fichero `.jar` que genera cada modelo se descarga de la web oficial de la ATC y se ejecuta en el servidor. Por seguridad, cada módulo de modelo fija junto a la URL de descarga el hash SHA-256 del JAR, y solo se ejecuta un JAR cuyo contenido coincida con ese hash.

Si la ATC publica un fichero nuevo antes de que se actualice el módulo, la generación del modelo da un error que muestra el hash del fichero descargado. Tras comprobar que el fichero es el publicado por la ATC, un administrador puede aceptarlo creando el parámetro del sistema `l10n_es_atc.jar_sha256.<nombre_del_jar>` (por ejemplo `l10n_es_atc.jar_sha256.pa-mod420.jar`) con ese hash.
