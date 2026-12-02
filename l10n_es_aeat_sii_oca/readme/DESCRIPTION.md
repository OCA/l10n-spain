Módulo para la presentación inmediata del IVA
<https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/SII-Descripcion-ServicioWeb-v1-1_es_es.pdf>

En facturas y rectificativas recibidas, si el año y el periodo de
deducción están informados, una restricción obliga a marcar el
indicador. El envío manda entonces `ADeducirEnPeriodoPosterior` = S,
`EjercicioDeduccion` y `PeriodoDeduccion`. Las facturas emitidas no
llevan estos campos.

Cualquier rectificativa de compra puede marcar el indicador. Si la
factura origen tiene deducción posterior y ese periodo sigue siendo
posterior al de liquidación de la rectificativa, esta lo copia.

El periodo de liquidación de una compra nueva sale de la fecha contable
si el indicador no está marcado. Con el indicador, sale de la fecha de
registro contable (`FechaRegContable`). Hasta que la AEAT acepta el
envío, esa fecha es la del día. Si la factura ya no está pendiente de
envío (modificación A1), si el estado es enviada con errores o si se
comunica la baja, se reutiliza el periodo guardado. La fecha contable
de la factura no se modifica ni se envía al SII.

El periodo de deducción ha de ser posterior al de liquidación y tener
la periodicidad de la compañía (mensual o trimestral), también si cambia
de ejercicio. El ejercicio no puede ser posterior a
`invoice_date.year + 4`. El mensaje de error indica que el plazo se
cuenta desde la fecha de la factura. No se tiene en cuenta el pago.

`l10n_es_atc_sii_oca` llama al mismo método y el diccionario incluye los
tres campos.

La lectura de los preceptos es orientativa y conviene que la valide un
profesional colegiado.

Norma AEAT:

- Ley 37/1992, art. 99.Tres y art. 114.Dos; criterio de caja, arts. 163
  terdecies.Tres y 163 quinquiesdecies.Uno:
  <https://www.boe.es/buscar/act.php?id=BOE-A-1992-28740>
- Preguntas frecuentes SII (versión 1.1, 23/04/2026), apartados 4.1, 4.9
  y 4.27:
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/FaqGral/FAQs_SII_23_04_2026.pdf>
- Descripción del servicio web SII (versión 1.1, 01/02/2026):
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/SII-Descripcion-ServicioWeb-v1-1_es_es.pdf>
- Validaciones y errores SII (versión 1.1), errores 1348 a 1356:
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/Validaciones_ErroresSII_v1.1.pdf>

Norma ATC:

- Ley 20/1991, art. 33.3:
  <https://www.boe.es/buscar/act.php?id=BOE-A-1991-14463>
- Preguntas frecuentes SII de la Agencia Tributaria Canaria, apartados
  1.17, 4.1 y 4.30:
  <https://www3.gobiernodecanarias.org/tributos/atc/documents/65729/240181/Preguntas_frecuentes_SII.pdf>
