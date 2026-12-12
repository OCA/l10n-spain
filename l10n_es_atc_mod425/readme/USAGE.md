1.  Ir a `Contabilidad \> Declaraciones ATC \> Modelo 425`.
2.  Pulsar en el botón `Crear`
3.  Seleccionar el ejercicio fiscal.
4.  Seleccionar el tipo de declaración.
5.  Rellenar el teléfono y teléfono móvil.
6.  Guardar y pulsar en el botón "Calcular"
7.  Rellenar (si es necesario) aquellos campos que Odoo no calcula
    automáticamente. Entre ellos están [75] y [76], la base y la cuota
    del IGIC devengado por inversión del sujeto pasivo, que se rellenan
    con el importe neto del año, ya descontadas sus rectificaciones. La
    cuota deducible de esas compras sí se calcula, en [80] y [81], y sus
    rectificaciones en [88] y [89]. El resultado de la última
    autoliquidación del año va en [118] (a compensar) o en [119] (a
    devolver), nunca en las dos. Como comprueba el programa de la ATC,
    solo se rellena cuando [115] menos [116] es negativo, y es
    obligatorio si [115] es negativo y no hay devoluciones mensuales en
    [117].
8.  Cuando los valores sean los correctos, pulsar en el botón
    `Confirmar`
9. El boton `Generar declaración` permite generar el archivo .xml y usando el `.jar` provisto por la ATC se puede obtener la declaracion. Este puede ser en formato `.dec` cuando en el campo `Tipo de salida` se elija `telemático`; en caso contrario, se generará en formato `.pdf`. Con la declaración calculada solo se puede imprimir el borrador (`Tipo de salida` `Imprimir Borrador`); la autoliquidación final y el fichero de la presentación telemática se generan con la declaración confirmada, que antes comprueba los datos que pide el programa de la ATC.
