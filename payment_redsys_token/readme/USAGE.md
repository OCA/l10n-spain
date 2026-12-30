**Guardar una tarjeta**

1. Dar acceso al portal a un contacto y entrar con ese usuario.
2. Ir a **Mis métodos de pago** y añadir uno nuevo, o marcar "guardar
   mis datos de pago" al pagar un pedido o una factura.
3. Se redirige a Redsys. En el entorno de pruebas se puede usar la
   tarjeta `4548 8120 4940 0004`, caducidad `12/49`, CVV `123`.
4. Al volver, el token aparece en el portal y en la ficha del contacto.

Las tarjetas caducadas no se ofrecen para pagar.

Al pagar desde el portal con una tarjeta guardada, se redirige al cliente
a Redsys para que autentique el pago (3-D Secure).

**Cobrar una factura con la tarjeta guardada**

1. En una factura de cliente publicada, pulsar **Registrar pago**.
2. Elegir el diario y el método de pago de Redsys: Odoo propone la
   tarjeta guardada del cliente.
3. Al confirmar, se cobra con la tarjeta mediante la API REST de Redsys.
   Si el cobro va bien, el pago se registra y se concilia con la
   factura; si falla, el pago se cancela y la transacción queda en
   error con el motivo.

Para cobrar automáticamente las facturas pendientes, usar un módulo de
cobro automático con tokens, que funcionará con este proveedor.

**Eliminar una tarjeta guardada**

Al archivar un token Redsys, desde el portal (**Mis métodos de pago**) o
desde el backend, el módulo pide a Redsys que elimine la referencia de la
tarjeta. Si Redsys no la puede eliminar, el token no se archiva. Las
tarjetas caducadas o que Redsys rechaza como no válidas se archivan
automáticamente sin llamar a Redsys.

Otros módulos (por ejemplo, de contratos o suscripciones) pueden impedir
que se elimine un token Redsys sobrescribiendo `_can_be_deleted` y
`_get_deletion_error_message` del modelo `payment.token`:

```python
class PaymentToken(models.Model):
    _inherit = "payment.token"

    def _can_be_deleted(self):
        self.ensure_one()
        if self.provider_code == "redsys" and self.partner_id.has_active_contract:
            return False
        return super()._can_be_deleted()
```
