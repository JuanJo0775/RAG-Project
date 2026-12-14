# ADR-052: Todas las nubes se conectan desde el bot, también en una instalación nueva

**Fecha:** 2026-12-14. **Estado:** aceptada. Precisa ADR-049.

## Contexto

Quien instala el sistema debe poder conectar sus nubes sin usar su computador ni editar archivos.

## Decisión

- Google Drive y Box se autorizan en su propia página. La persona registra una vez su aplicación en el
  proveedor, con la dirección `<servicio>/cuenta/autorizado`, y escribe el ID y el secreto en la
  página del enlace de un solo uso. Al proveedor viaja un valor distinto del enlace.
- El permiso se guarda cifrado; el que Box renueva al usarse se vuelve a guardar.
- Sin `RAG_RCLONE_CONFIG` el sistema arranca sin nubes.

Sigue valiendo una cuenta por proveedor.

## Alternativas

- Traer una aplicación propia del proyecto: su secreto estaría en un repositorio público.
- El script en el PC: sigue sirviendo, pero no es necesario.

## Consecuencias

- Registrar la aplicación es un paso que solo puede hacer quien instala.
- Mientras no haya ninguna nube, lo que se envíe queda pendiente y se guarda al conectar una.
- OneDrive y pCloud siguen sin conexión.
