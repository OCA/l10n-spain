Deducción de facturas recibidas en un periodo posterior al de liquidación.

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
registro contable (`FechaRegContable`): la fecha del campo de registro
SII o, si está vacía, la fecha de envío. Es la misma fecha que viaja en
`FechaRegContable`, de modo que las dos no pueden discrepar. La fecha
contable del asiento no se usa para el plazo: la ATC cuenta los cuatro
días hábiles desde la entrada en el sistema contable, no desde la fecha
reflejada en el asiento. Si la factura ya no está pendiente de envío
(modificación A1),
si el estado es enviada con errores o si se comunica la baja, se reutiliza
el periodo guardado. La fecha contable de la factura no se modifica ni se
envía al SII.

El periodo de deducción ha de ser posterior al de liquidación y tener
la periodicidad de la compañía (mensual o trimestral), también si cambia
de ejercicio. Con el indicador marcado, el plazo de cuatro años se cuenta
desde la fecha de factura, que es la mejor aproximación del devengo en el
asiento (anticipos, emisión posterior o criterio de caja pueden
desplazarlo): el último ejercicio solo ofrece los periodos que empiezan
dentro de ese plazo. Una factura de febrero de 2025 admite hasta febrero
de 2029; marzo de 2029 ya queda fuera. Si la fecha de expedición supera
los cuatro años, no se ofrece ningún periodo. No se tiene en cuenta el
pago.

`l10n_es_atc_sii_oca` llama al mismo método y el diccionario incluye los
tres campos.

La lectura de los preceptos es orientativa y conviene que la valide un
profesional colegiado.

Norma AEAT:

- Ley 37/1992, art. 99.Tres:
  <https://www.boe.es/buscar/act.php?id=BOE-A-1992-28740>
- Preguntas frecuentes SII (versión 1.1, 23/04/2026), apartados 4.1 y
  4.27:
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/FaqGral/FAQs_SII_23_04_2026.pdf>
- Descripción del servicio web SII (versión 1.1, 01/02/2026):
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/SII-Descripcion-ServicioWeb-v1-1_es_es.pdf>
- Validaciones y errores SII (versión 1.1), errores 1348 a 1356:
  <https://sede.agenciatributaria.gob.es/static_files/Sede/Procedimiento_ayuda/G417/FicherosSuministros/V_1_1/Validaciones_ErroresSII_v1.1.pdf>

Norma ATC:

- Ley 20/1991, art. 33.3:
  <https://www.boe.es/buscar/act.php?id=BOE-A-1991-14463>
- Preguntas frecuentes SII de la Agencia Tributaria Canaria (versión
  1.1), apartados 4.1 y 4.30:
  <https://www3.gobiernodecanarias.org/tributos/atc/documents/65729/240181/Preguntas_frecuentes_SII.pdf>
