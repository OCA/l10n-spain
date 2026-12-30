Este módulo amplía el proveedor de pago nativo `payment_redsys` para que
los clientes puedan guardar su tarjeta y se les pueda cobrar después con
ella:

- Almacenamiento tokenizado de tarjetas mediante redirección a Redsys
  (*Credential on File*), al añadir un método de pago desde el portal o
  al marcar "guardar mis datos de pago" durante un pago.
- Pagos con la tarjeta guardada:
  - con el cliente presente (por ejemplo, al pagar desde el portal), en
    la página de Redsys con la tarjeta guardada, con autenticación 3-D
    Secure;
  - sin el cliente (por ejemplo, al cobrar una factura desde el
    backend), directamente mediante la API REST de Redsys como operación
    iniciada por el comercio (MIT), de importe variable.
- Eliminación de la referencia de la tarjeta en Redsys al archivar el
  token, con restricciones extensibles por otros módulos.


