Para crear un modelo, por ejemplo de un trimestre del año:

1.  Ir a Contabilidad \> Declaraciones ATC \> Modelo 417

2.  Pulsar en el botón "Crear"

3.  Seleccionar el ejercicio fiscal y el tipo de período, los periodos
    incluidos se calculan automáticamente

4.  Guardar y pulsar en el botón "Calcular"

5.  Rellenar (si es necesario) aquellos campos que Odoo no calcula
    automáticamente:
    - Cuotas ganaderas y pesqueras: Casilla \[36\]
    - Cuotas de bienes de inversión: Casilla \[37\]
    - Cuota Antes del inicio de la actividad: Casilla \[38\]
    - Cuota prorrata: Casilla \[39\]
    - Regularización de cuotas: Casilla \[42\]
    - Cuotas a compensar: Casilla \[43\]
    - A deducir: Casilla \[44\]
    - Operaciones realizadas en el ejercicio (solo en el período 12,
      casillas \[52\] a \[65\]; la \[52\] se calcula desde las bases
      devengadas del período y puede ajustarse al total anual, y la
      \[65\] es la suma 52+53+54+55+56+57+58+59+60+61+62-63-64):
      - Operaciones en régimen general: Casilla \[52\] (calculada)
      - Operaciones en régimen especial del criterio de caja: Casilla \[53\]
      - Exportaciones definitivas y asimiladas: Casilla \[54\]
      - Operaciones relativas a áreas exentas: Casilla \[55\]
      - Operaciones interiores exentas art. 25 Ley 19/1994: Casilla \[56\]
      - Otras operaciones exentas con derecho a deducción: Casilla \[57\]
      - Operaciones exentas sin derecho a deducción: Casilla \[58\]
      - Operaciones no sujetas o con inversión del sujeto pasivo: Casilla \[59\]
      - Régimen especial de agricultura, ganadería y pesca: Casilla \[60\]
      - Régimen especial de bienes usados: Casilla \[61\]
      - Régimen especial de agencias de viajes: Casilla \[62\]
      - Entregas de inmuebles y operaciones financieras no habituales: Casilla \[63\]
      - Entregas de bienes de inversión para el transmitente: Casilla \[64\]
      - Total volumen de operaciones: Casilla \[65\] (calculada)

      La casilla \[52\] debe ajustarse después de pulsar «Calcular»,
      porque volver a calcular sobrescribe el ajuste manual.

6.  Cuando los valores sean los correctos, pulsar en el botón
    "Confirmar"

7.  Para crear el movimiento correspondiente, pulsar en el botón "Crear
    asiento"

8.  Teniendo en cuenta los valores, rellenar el PDF modelo 417 de la
    AEAT

9. El boton `Generar declaración` permite generar el archivo .xml y usando el `.jar` provisto por la ATC se puede obtener la declaracion. Este puede ser en formato `.dec` cuando en el campo `Tipo de salida` se elija `telemático`; en caso contrario, se generará en formato `.pdf`. Con la declaración calculada solo se puede imprimir el borrador (`Tipo de salida` `Imprimir Borrador`); la autoliquidación final y el fichero de la presentación telemática se generan con la declaración confirmada, que antes comprueba los datos que pide el programa de la ATC.
