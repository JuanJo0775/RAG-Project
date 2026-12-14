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

## Adición (14-dic-2026): Box sin aplicación propia

- La consola de desarrollador de Box no siempre deja guardar la dirección de vuelta en una cuenta
  personal, y sin eso no se podía volver a conectar.
- La página de Box acepta además el permiso que imprime `rclone authorize "box"` en un computador:
  usa la aplicación que trae rclone, así que no se escribe ID ni secreto.
- Solo Box: la aplicación compartida de rclone para Google se queda sin cuota.
- Costo: esta vía necesita un computador una vez. La de la aplicación propia se mantiene.
