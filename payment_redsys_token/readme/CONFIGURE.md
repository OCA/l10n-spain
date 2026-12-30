1. Ir a **Contabilidad / Configuración / Proveedores de pago** y abrir
   el proveedor **Redsys**.
2. En la pestaña **Credenciales**, introducir los datos del comercio.
   Para el entorno de pruebas de Redsys se pueden usar estos valores
   públicos:

   | Campo             | Valor de ejemplo (modo test)       |
   |-------------------|------------------------------------|
   | Estado            | `Test`                             |
   | Merchant Code     | `999008881`                        |
   | Merchant Terminal | `001`                              |
   | Secret Key        | `sq7HjrUOBfKmC576ILgskD5srU870gJ7` |

3. Activar **Permitir guardar métodos de pago** para que los clientes
   puedan guardar su tarjeta.
4. En la pestaña **Configuración**, indicar en **Divisas** la moneda del
   terminal Redsys (normalmente EUR). Las tarjetas se validan en esa
   moneda y el proveedor solo se ofrece para pagos en ella.
5. Comprobar que el proveedor tiene un **Diario** asignado, necesario
   para cobrar facturas con la tarjeta guardada.
