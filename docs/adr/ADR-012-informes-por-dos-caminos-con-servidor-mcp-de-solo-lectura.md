# ADR-012 · Informes por dos caminos con servidor MCP de solo lectura

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** Claude ya hace buenos informes con datos y una skill.
- **Decisión:** camino A, Claude externo por MCP de solo lectura por espacio; camino B, el núcleo replica el flujo con las mismas skills.
- **Descartadas:** acceso directo a la base; solo generador interno.
- **Consecuencias:** informes grandes sin gastar el tope; MCP por HTTPS; skills versionadas; citas en ambos caminos.
- **Origen:** C10 sección 7, SD-10.
