Para configurar este módulo es necesario:

1.  Configurar las URLs de los servicios SOAP del SII.

    Las URLs se almacenan en cada registro de **Agencia tributaria**, no
    directamente en la compañía:

    1.  En **Contabilidad > Configuración > AEAT > Agencia tributaria**,
        abra la agencia correspondiente y entre en la pestaña **SII**.
    2.  Configure las URLs en los campos **WSDL** de los suministros que
        corresponda.
    3.  Si desea usar el entorno de pruebas, configure también los campos
        **Test Address**. Cuando está activo **Es el entorno de pruebas del
        SII** en la compañía, el módulo utiliza la dirección de pruebas
        si está informada.

    Las URLs pueden variar según la comunidad o agencia tributaria. En
    **Configuración > Compañías**, abra la compañía y, en la pestaña
    **AEAT**, seleccione la agencia tributaria correspondiente. Después,
    en la pestaña **SII**, active o desactive el entorno de pruebas según
    corresponda.

2.  Los certificados deben alojarse en una carpeta accesible por la
    instalación de Odoo.
3.  Preparar el certificado. El certificado enviado por la FNMT es en
    formato p12, este certificado no se puede usar directamente con
    Zeep. Se tiene que extraer la clave pública y la clave privada.

El parámetro del sistema l10n_es_aeat_sii_oca.sii_batch almacena el
número de facturas máximo que se enviarán al SII cada vez que se realice
un envío. El valor por defecto es 500. Las facturas se envían agrupadas en
una sola petición por compañía, agencia tributaria, libro (emitidas o
recibidas) y tipo de comunicación (alta o modificación), con un máximo de
10.000 registros por petición, que es el límite de la AEAT. Las
anulaciones se agrupan del mismo modo.

En Linux se pueden usar los siguientes comandos:

- Clave pública: "openssl pkcs12 -in Certificado.p12 -nokeys -out
  publicCert.crt -nodes"
- Clave privada: "openssl pkcs12 -in Certificado.p12 -nocerts -out
  privateKey.pem -nodes"
