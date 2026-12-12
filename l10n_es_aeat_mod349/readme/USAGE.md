Ir a:

- Contabilidad / Informes AEAT / Modelo 349
- Crear un nuevo registro e informar los datos básicos de la
  declaración.
- Pulsar 'Calcular' y revisar el resultado. Pulsar el botón 'Imprimir'
  para obtener el resultado en PDF.
- Para excluir ciertas operaciones de la declaración, ir a las pestañas
  'Registros de empresas' o 'Rectificaciones', y eliminar, en la seccion
  'Detalles', las operaciones que se desee excluir de la declaración.

Consideraciones importantes:

- En caso de indicar el tipo de declaración 'Suplementaria' o 'Normal'
  se propondrán todas las operaciones que apliquen para el periodo.
- En caso de indicar 'Complementaria', se propondrán únicamente aquellas
  operaciones que no hubieran sido aún presentadas en otra declaración.
- La clave de operación de cada impuesto es la etiqueta del 349
  (mod349[E], mod349[A]...) que Odoo core pone en la línea de reparto de
  la base del impuesto. Para cambiarla o declarar un impuesto propio,
  basta con poner esa etiqueta en el impuesto. Las facturas marcadas como
  operación triangular se declaran con la clave T.
- En la clave C (sustituciones en acuerdos de ventas de bienes en
  consigna), la empresa de la factura es el destinatario sustituido. Tras
  calcular, se indica el empresario sustituto en cada registro de clave
  C; se mantiene al volver a calcular, y las rectificaciones toman el de
  la declaración que corrigen. Debe ser del mismo Estado miembro que el
  sustituido.
