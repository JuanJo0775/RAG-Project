# ADR-045: El chat de IA propone y la persona confirma en el bot

**Fecha:** 2026-12-13. **Estado:** aceptada. Precisa ADR-035 (solo lectura) y respeta ADR-015.

## Contexto

Pedir un cambio desde el chat de IA es cómodo, pero ese chat lee documentos de terceros que pueden
traer instrucciones escondidas. Escribir directo es un riesgo que no se puede cerrar.

## Decisión

- Una sola herramienta, `proponer_cambio`: título, fecha, borrar o renombrar un tema.
- Solo deja la propuesta y manda al bot un mensaje con el cambio exacto y Sí o No. Nada cambia hasta
  que la persona toca Sí; borrar pide además el PIN.
- Solo sobre lo que el chat puede leer: lo sensible no existe para él.
- Se contesta una vez, vence a los 7 días y hay como mucho 10 sin contestar por persona.

## Consecuencias

- El bot sigue siendo el único lugar donde algo cambia.
- Un documento malicioso puede, como mucho, provocar un aviso que se rechaza.
