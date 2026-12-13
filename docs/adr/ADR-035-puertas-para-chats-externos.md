# ADR-035: Cualquier chat de IA entra por MCP, con clave o con OAuth, y solo lee

**Fecha:** 2026-12-13. **Estado:** aceptada. Concreta el camino A de ADR-012.

## Contexto

La persona puede usar Claude, ChatGPT, Gemini, Mistral, Perplexity, opencode, Kimi Code u otro.
Todos hablan MCP o no tienen conectores, y no se autentican igual: ChatGPT solo admite OAuth o
nada; otros admiten una clave fija; varios chats web no admiten servidores MCP.

## Decisión

- Un servidor MCP propio por HTTP, sin estado y sin SDK.
- Dos puertas: la clave en `Authorization: Bearer`, y OAuth 2.1 (PKCE S256, registro dinámico,
  renovación que rota). En OAuth la persona se identifica pegando su clave; no hay contraseñas.
- La clave es por persona y espacio, se crea y se quita en el bot. Se guardan solo huellas.
- Solo lectura en transacciones de solo lectura; nada sensible; cada llamada queda registrada.
- Para chats sin conectores, un archivo con las fuentes y las reglas de cita.

## Consecuencias

- Sin dependencias nuevas. Sin dirección pública (`RAG_URL_PUBLICA`) no hay conexión.
- El registro de clientes no guarda nada: el identificador lleva sus destinos firmados.
- No se valida `Origin`: no hay credenciales que el navegador envíe solo.
- Lo que el chat lee pasa a la empresa de ese chat; el bot lo dice antes de crear la clave.
- El lugar de cada fragmento se calcula al leer; en Word no hay páginas y se numeran partes.
