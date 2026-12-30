Este módulo permite calcular, gestionar, contabilizar y exportar para su
presentación telemática ante la Agencia Estatal de Administración Tributaria
(AEAT) el **Modelo 200** (*Declaración-liquidación anual del Impuesto sobre
Sociedades e Impuesto sobre la Renta de no Residentes para establecimientos
permanentes y entidades en régimen de atribución de rentas constituidas en el
extranjero con presencia en territorio español*, procedimiento **GE04**).

Funcionalidades principales:

- **Integración completa con el ecosistema OCA**:
  - `l10n_es_aeat` y `l10n_es_aeat_partner_check`: flujo estándar de
    declaraciones AEAT, validación censal NIF/nombre en la AEAT de
    administradores, socios, representantes, titular real y secretario, mapeo
    de impuestos de retenciones soportadas y asiento contable de liquidación.
  - `l10n_es_mis_report` y `mis_builder`: cálculo automático de las 574
    casillas contables de **Balance** (Normal, Abreviado y PYMES), **Cuenta de
    Pérdidas y Ganancias** (Normal, Abreviado y PYMES) y **Estado de Cambios en
    el Patrimonio Neto (ECPN)** a partir del PGC 2008, con soporte de ajuste
    manual por casilla y recálculo automático de subtotales.
  - `report_xlsx`: exportación de informe de trabajo completo en Excel
    (`.xlsx`) además del resumen en PDF.
- **Liquidación íntegra del Impuesto sobre Sociedades**:
  - Catálogo oficial de los **75 caracteres de la declaración** (Página 1) y de
    los **101 tipos de correcciones al resultado contable** (Páginas 12, 13 y
    desglose permanente/temporaria en Página 20 bis).
  - Corrección automática del gasto/ingreso contable por Impuesto sobre
    Sociedades (`[00301]` / `[00302]`).
  - **Reserva de capitalización** (art. 25 LIS), compensación FIFO de **Bases
    Imponibles Negativas (BINs)** por ejercicio de origen (Página 15) y
    **Reserva de nivelación** para empresas de reducida dimensión (art. 105
    LIS).
  - Tipo general o escala dual para microempresas/ERD, bonificaciones,
    deducciones por doble imposición e incentivos (I+D+i, inversiones,
    donativos), retenciones e ingresos a cuenta (`473`), pagos fraccionados del
    Modelo 202 (`1P`, `2P`, `3P`), propuesta de **aplicación de resultados**
    (Página 20 quater), **Documento de Ingreso o Devolución (`DID00`)** y
    generación del asiento de liquidación del impuesto (`6300` / `473` /
    `4752` o `4709`).
- **Doble exportación oficial para la AEAT**:
  - **Fichero BOE de presentación telemática directa (`.200`)**: conforme al
    Diseño de Registro oficial `DR200e25` de la AEAT (`ISO-8859-1`, contenedor
    `<T2000{ejercicio}0A0000>`, cabecera `<AUX>` y páginas `<T20001000>` a
    `<T200DID00>`).
  - **Fichero XML de estados contables (`mod2002025.xsd`)**: validado
    automáticamente contra el esquema XSD oficial de la AEAT para la
    importación directa de Balance, PyG y ECPN en **Sociedades WEB**.
