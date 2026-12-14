# ADR-051: Desconectar una nube desde el bot mudando antes sus archivos

**Fecha:** 2026-12-14. **Estado:** aceptada. Precisa ADR-049 y ADR-050.

## Contexto

Quien instala el sistema debe poder cambiar de nubes desde el bot. Quitar una cuenta sin más deja
archivos sin copia.

## Decisión

Control → Nubes → Desconectar deja la cuenta «saliendo»: no recibe nada más. Un proceso de fondo
baja cada objeto, lo sube a otra nube, comprueba su huella y solo entonces quita la copia vieja.
Cuando no le queda nada, la cuenta se retira y no vuelve al reiniciar, venga de `RAG_CUENTAS` o del
bot.

Se niega si es la única nube con archivos, si no cabe en las demás o si hay archivos con doble copia
y no quedan dos proveedores distintos.

## Alternativas

- Borrar la cuenta y reponer después: pierde lo que tenía una sola copia.
- Pedir que la persona mueva los archivos: el sistema es el único que sabe dónde están.

## Consecuencias

- Si un archivo no se puede mudar, nada se borra, se avisa una vez y se reintenta.
- Los respaldos de la base guardados en esa cuenta se borran; los siguientes van a las demás.
- Los permisos en la web del proveedor no se revocan: eso se hace en la cuenta.

## Adición del 14-dic-2026

Tras la [revisión](../revision-2026-12-14.md): la salida se puede cancelar; una nube no se quita
mientras haya subidas en curso hacia ella; sus claves se borran al retirarla; y una cuenta con la
contraseña o el permiso vencidos vuelve a entrar sin desconectarse, comprobando que sea la misma
bajando un objeto que ya guarda.
