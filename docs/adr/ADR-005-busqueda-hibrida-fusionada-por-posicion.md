# ADR-005 · Búsqueda híbrida fusionada por posición

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** nombres, códigos y fechas exactos y también significados; metas obligatorias.
- **Decisión:** filtro exacto en SQL; búsqueda textual y vectorial sobre fragmentos fusionadas por RRF (constante 60, 50 mejores de cada una); expansión por relaciones.
- **Descartadas:** solo vectores; solo texto; fusión por puntajes calibrados.
- **Consecuencias:** robusto sin calibración; el índice semántico se retira si no mejora el conjunto de prueba.
- **Origen:** DR-02, DR-03, SD-05.
