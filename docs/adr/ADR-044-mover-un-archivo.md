# ADR-044: Mover un archivo es guardarlo en el destino y mandar el de origen a la papelera

**Fecha:** 2026-12-13. **Estado:** aceptada.

## Contexto

Las claves de cifrado, la cuota, la organización y la seguridad por filas son por espacio. Reescribir
el espacio de un archivo tocaría todas sus tablas.

## Decisión

- Se vuelve a pedir el original al canal y se registra en el destino como un envío nuevo, con su
  cuota y sus tipos permitidos; el de origen va a la papelera (ADR-042).
- Si el destino no lo admite, se restaura y no cambia nada.
- Un invitado solo mueve lo que envió. Pide el PIN como al borrar.
- Lo marcado sensible no se mueve: en el destino se volvería a leer con IA.

## Consecuencias

- En el destino se analiza y organiza otra vez; las correcciones hechas no pasan.
- Un audio del que solo queda la transcripción y un original depurado no se pueden mover.
- Depende de que el canal siga entregando el original.
