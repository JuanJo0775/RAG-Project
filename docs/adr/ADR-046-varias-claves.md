# ADR-046: Varias claves para conectar chats de IA

**Fecha:** 2026-12-13. **Estado:** aceptada. Precisa ADR-035.

## Contexto

Había una sola clave por persona y espacio: para conectar un segundo chat había que guardarla o
crear otra, que desconectaba el primero.

## Decisión

- Hasta 5 claves por persona y espacio, numeradas. Crear una no toca las demás.
- Cada clave sirve en una o varias IA; la lista muestra el nombre que cada una dice tener (no se
  verifica).
- Renovar o quitar una clave corta solo lo conectado con ella, y el bot lo avisa antes.
- Las claves anteriores a este cambio son la número 1. Sin migración.

## Consecuencias

- Quien quiera separar sus chats usa una clave para cada uno; quien no, una para todos.
