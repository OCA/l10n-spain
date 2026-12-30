# Java para los programas de ayuda de la ATC

Los modelos de la ATC necesitan, antes de instalar los módulos, un Java 8 u 11
(Java 17 o posterior no sirve) y la fuente Arial de las fuentes centrales de
Microsoft.

En Ubuntu bastan los paquetes que declaran los manifiestos: `openjdk-8-jdk`,
`ttf-mscorefonts-installer` y `fontconfig`.

## Ejemplo: Debian 12

Debian 12 no trae OpenJDK 8 ni 11, así que instale Eclipse Temurin 11 desde el
repositorio de Adoptium:

```bash
sudo apt-get install -y --no-install-recommends wget apt-transport-https gpg ca-certificates
wget -qO - https://packages.adoptium.net/artifactory/api/gpg/key/public | gpg --dearmor | sudo tee /etc/apt/trusted.gpg.d/adoptium.gpg >/dev/null
echo "deb https://packages.adoptium.net/artifactory/deb bookworm main" | sudo tee /etc/apt/sources.list.d/adoptium.list
sudo apt-get update && sudo apt-get install -y --no-install-recommends temurin-11-jre
```

También funciona `temurin-8-jre` de ese mismo repositorio.

Compruebe que `java` apunta a Temurin 11. Si hay otro JDK instalado, selecciónelo
(`sudo update-alternatives --config java` abre el selector interactivo):

```bash
sudo update-alternatives --set java /usr/lib/jvm/temurin-11-jre-amd64/bin/java
java -version
```

Para las fuentes, añada el repositorio `contrib` e instale Arial con
`ttf-mscorefonts-installer`; el paquete pide aceptar su licencia:

```bash
echo "deb http://deb.debian.org/debian bookworm contrib" | sudo tee /etc/apt/sources.list.d/contrib.list
sudo apt-get update
echo "ttf-mscorefonts-installer msttcorefonts/accepted-mscorefonts-eula select true" | sudo debconf-set-selections
sudo apt-get install -y --no-install-recommends ttf-mscorefonts-installer fontconfig
```

Sin Arial no se genera ni el `.dec` ni el PDF.
