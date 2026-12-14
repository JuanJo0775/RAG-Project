# ADR-049: La administración conecta otra nube desde el bot

**Fecha:** 2026-12-14. **Estado:** aceptada. Precisa ADR-006.

## Contexto

Sumar una cuenta pedía un script en el PC y reemplazar un archivo en el alojamiento. Ese archivo
puede llevar un permiso ya vencido de otra nube (Box los renueva al usarse) y dejarla desconectada.

## Decisión

En Control → Nubes se ven las cuentas y lo que ocupa cada una, y se conecta otra. El bot da un enlace
de un solo uso (10 minutos, 5 intentos) a una página del sistema donde se escriben el correo y la
contraseña de aplicación. El sistema prueba el acceso, guarda los datos cifrados en la base y usa la
cuenta sin reiniciar. Primer proveedor: Koofr.

Sigue valiendo una cuenta por proveedor: no se suman cupos con varias.

## Alternativas

- El script de siempre: no necesita código, pero tiene el riesgo descrito.
- Escribir la clave en el bot: queda en el chat.

## Consecuencias

- Los proveedores que dan permiso por su propia página (Google, Box, OneDrive, pCloud) siguen por el
  script: cada uno exige registrar una aplicación.
- El enlace vive en la memoria del proceso; si reinicia, se pide otro.
- Las nubes conectadas así dependen de la clave maestra y de la base, como los demás permisos.
