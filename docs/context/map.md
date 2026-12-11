# Map of the project

| Area | Code | ADR | Requirements |
| --- | --- | --- | --- |
| dominio | src/rag/dominio | ADR-001, ADR-002, ADR-003 | C01, RQF-01, RQF-03 |
| ingesta | src/rag/aplicacion, src/rag/trabajadores | ADR-004 | C04, RQF-01 a RQF-14 |
| almacenamiento | src/rag/adaptadores, src/rag/puertos | ADR-006, ADR-007 | C02, RQF-02 a RQF-04, RQF-45 a RQF-48 |
| organizacion | src/rag/aplicacion | ADR-003, ADR-015 | C05, RQF-15 a RQF-23 |
| recuperacion | src/rag/aplicacion | ADR-005 | C03, RQF-24 a RQF-30 |
| generacion | src/rag/aplicacion | ADR-012, ADR-013 | C06, RQF-31 a RQF-37 |
| canal | src/rag/adaptadores | ADR-010 | C07, RQF-38 a RQF-44 |
| seguridad | src/rag | ADR-014, ADR-015 | C08, RQF-49, RQF-50, RNF-27 a RNF-35 |
| ia | src/rag/adaptadores, src/rag/puertos | ADR-011 | C08, C10 |
| operacion | .github/workflows, src/rag/config | ADR-008, ADR-009, ADR-016 | C09, C11 |

Todos los ADR están en `docs/adr/` (un archivo por decisión; índice en `docs/adr/README.md`); los capítulos (Cxx) en `docs/capitulos/`.
