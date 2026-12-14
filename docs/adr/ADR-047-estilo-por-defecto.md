# ADR-047: El chat externo recibe un estilo de documento por defecto

**Fecha:** 2026-12-13. **Estado:** aceptada. Precisa ADR-012.

## Contexto

El Word del bot sigue un diseño sobrio (A4, Times 12, sin colores). Un chat conectado por MCP no lo
conocía y armaba los informes con su propio diseño.

## Decisión

El servidor entrega ese diseño en sus instrucciones, en `plantillas`, en los pedidos y en el archivo
de fuentes. Es el que vale por defecto: una skill propia o una petición de la persona mandan sobre él.

Junto al estilo van los pasos para armar un informe (C06 §3 a §6). La guía, skill o petición que la
persona ponga en el chat tiene prioridad sobre el estilo y los formatos del servidor.

## Consecuencias

- Los informes salen parecidos en el bot y en cualquier chat.
- Es una indicación: cuánto la cumple depende de cada chat.
