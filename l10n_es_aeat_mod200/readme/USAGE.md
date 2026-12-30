1. Vaya a *Contabilidad > Informes > Declaraciones AEAT > Modelo 200
   (Impuesto sobre Sociedades)* y cree una nueva declaración.
2. Seleccione el **Ejercicio** y verifique las **Fechas** (`date_start` /
   `date_end`), el **CNAE**, las modalidades de **Balance / PyG / ECPN** y
   marque en la pestaña **Identificación y Caracteres (Pág. 1)** los caracteres
   aplicables a la entidad.
3. Revise la pestaña **Administradores, Socios y Titular Real (Págs. 1-2)**;
   puede pulsar el botón **Comprobar NIFs en AEAT** para validar censalmente los
   contactos vinculados mediante `l10n_es_aeat_partner_check`.
4. Pulse **Calcular**:
   - Se evalúan automáticamente las plantillas de `l10n_es_mis_report` para
     poblar todas las casillas de **Balance (Págs. 3-6)**, **Cuenta de PyG
     (Págs. 7-8)** y, si procede, **ECPN (Págs. 9-11)**, verificando que el
     descuadre Activo − Patrimonio Neto y Pasivo sea `0,00`.
   - En cualquier casilla contable puede activar **Ajuste manual** e indicar un
     importe específico; los subtotales y totales se recalculan de forma
     automática.
   - Se proponen automáticamente la corrección del Impuesto sobre Sociedades
     contabilizado (`[00301]` / `[00302]`), los ajustes configurados por cuenta,
     las retenciones soportadas (`473` y mapeo de impuestos) y los pagos
     fraccionados del Modelo 202.
5. En las pestañas **Ajustes al Resultado (Págs. 12-13 y 20 bis)** y **BINs y
   Reservas (Págs. 15 y 20 bis)**:
   - Añada las correcciones permanentes o temporarias adicionales que procedan.
   - Registre las Bases Imponibles Negativas pendientes de ejercicios anteriores
     y pulse **Compensar BINs automáticamente (FIFO)** si desea aplicarlas hasta
     el límite disponible.
   - Indique, en su caso, las reducciones por **Reserva de capitalización** o
     **Reserva de nivelación** y complete las deducciones o bonificaciones en
     **Liquidación IS (Págs. 14 y 14 bis)**.
6. Revise la pestaña **Aplicación Resultados e Ingreso/Devolución (Pág. 20D /
   DID)** para comprobar la propuesta de reparto del resultado (`[00653] =
   [00666]`), la forma de pago o devolución y la cuenta bancaria **IBAN**.
7. Pulse **Confirmar** (y, si desea generar el asiento contable de liquidación
   del Impuesto sobre Sociedades, pulse **Publicar**).
8. Para presentar o revisar la declaración dispone de cuatro salidas:
   - **Exportar a BOE**: genera el fichero oficial `.200` (`DR200e25`) para su
     presentación telemática o importación completa en **Sociedades WEB**.
   - **Exportar XML Contable (Sociedades WEB)**: genera y valida contra
     `mod2002025.xsd` el fichero XML de estados contables para su carga directa
     en Sociedades WEB.
   - **Imprimir > Resumen Modelo 200 (PDF)** y **Modelo 200 - Hoja de trabajo
     (XLSX)** para auditoría y archivo documental.
