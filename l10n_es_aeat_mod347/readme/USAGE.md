Para realizar una declaración del modelo 347:

1.  Vaya a *Facturación \> Declaraciones AEAT \> Modelo 347*.
2.  Pulse en el botón "Crear".
3.  Seleccione el año para la declaración.
4.  Pulse en "Calcular".
5.  Al cabo de un rato (dependerá de la cantidad de registros que
    tenga), aparecerá una nueva pestaña "Registros de empresas", en la
    que se podrán revisar cada uno de los registros detectados.
6.  Si la línea del registro aparece en rojo, significa que falta algún
    dato que debe ser rellenado para poder realizar la declaración en la
    AEAT.
7.  Puede enviar masivamente los datos de todos los registros al primer
    contacto de facturación que esté establecido en la empresa pulsando
    el botón "Enviar correos electrónicos". Esto realizará el envío
    masivo, dejando el mensaje enviado en el hilo de comunicación
    (chatter) de cada registro. En ese momento, todos los registros
    pasarán a estado "Enviado"
8.  Puede acceder a los detalles del registro y ver el hilo de
    comunicación pulsando sobre el smart-button "Registros" que aparece
    en la parte superior derecha de la pestaña "Registros de empresa".
9.  También se pueden realizar envíos aislados de cada registro si
    todavía no está en estado "Enviado" (o pulsando previamente en el
    botón "Establecer a pendiente" de la vista de detalle), pulsando
    sobre el botón "Enviar" de la vista de detalle, o en el icono del
    sobre en la vista de listado.
10. Puede registrar a mano la conformidad o disconformidad del registro
    pulsando sobre los botones del check de verificación o de la X en la
    vista de listado, o bien sobre los botones "Confirmar como válido" o
    "Establecer a no válido" de la vista de detalle del registro.
11. Cuando establezca como válido el registro, la línea aparecerá en un
    gris atenuado, y si por el contrario lo establece como no válido,
    aparecerá en un marrón claro.
12. En la plantilla del correo enviado a las empresas, se incluyen 2
    botones que permiten la aceptación/rechazo automático del registro.
    **NOTA:** Para poder realizarlo, su Odoo debe ser accesible al
    exterior y tener bien configurados URL, redirecciones, proxy, etc.
    Cuando la empresa externa pulse en uno de esos botones, se realizará
    la validación/rechazo en el registro.
13. La empresa externa también puede responder al correo recibido, y
    entonces la respuesta se colocará en el hilo de ese registro y
    notificará a los seguidores que estén del mismo. Por defecto, el
    único seguidor que se añade es el usuario que ha realizado la
    declaración. **NOTA:** Para que esto funcione, debe tener bien
    configurado todos los parámetros relativos a catchall, correo
    entrante, etc.
14. Las líneas de las facturas de cliente con un inmueble (el local que
    la compañía alquila al cliente) se declaran aparte en un registro de
    empresa marcado como arrendamiento de local de negocio, con el
    importe de los alquileres IVA incluido, y crean un registro de
    inmueble por cliente e inmueble con los datos del inmueble, sea cual
    sea su importe. El resto de operaciones del cliente quedan en su
    registro general. El límite de importe se aplica al total de
    operaciones del cliente, y los cobros en efectivo se reparten entre
    los dos registros según la parte de alquiler de las facturas cobradas.
    Recalcular uno de los dos registros recalcula ambos y vuelve a
    repartir el efectivo del cliente.
15. También puede introducir manualmente los registros de inmuebles para
    aquellos que no estén reflejados en el modelo 115, eligiendo un
    inmueble para rellenar sus datos o escribiéndolos. Al calcular se
    vuelven a crear los registros de inmuebles calculados y se mantienen
    los manuales, sin crear el calculado de un cliente e inmueble que ya
    declara un registro manual con ese inmueble o su referencia catastral.
16. Una vez cotejados todos los registros, se puede pulsar en el botón
    "Confirmar" para confirmar la declaración y dejar los datos ya
    fijos.
17. Pulsando en el botón "Exportar a BOE", podrá obtener un archivo para
    su subida en la web de la AEAT.
