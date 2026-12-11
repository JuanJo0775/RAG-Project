# ADR-014 · El espacio como frontera de seguridad con doble barrera

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** crecimiento a varios usuarios y espacios.
- **Decisión:** todo registro con espacio; repositorio que lo exige y seguridad por filas de PostgreSQL; contexto de IA y MCP sin mezclar espacios.
- **Descartadas:** una base por espacio; solo filtro en el código.
- **Consecuencias:** aislamiento verificable con pruebas de dos espacios; variable de sesión del espacio obligatoria.
- **Origen:** DS-01, RF-06, SD-01.
