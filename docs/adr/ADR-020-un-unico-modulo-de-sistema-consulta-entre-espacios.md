# ADR-020 · Un único módulo de sistema consulta entre espacios

- **Estado:** Aceptado
- **Fecha:** 2026-12-07
- **Fuente:** SGI-SDD-001

- **Contexto:** al llegar un mensaje, un código de invitación o el turno de una tarea, todavía no se sabe de qué espacio es; la seguridad por filas lo impediría ver.
- **Decisión:** `adaptadores/postgres/sistema.py` usa la conexión dueña solo para averiguar el espacio (de una persona, de una invitación, de la siguiente tarea) y para tablas del sistema sin espacio (`usuario`, `intento`, `uso_de_cuenta`, `credencial`). Todo lo demás pasa por `en_espacio`.
- **Descartadas:** funciones con privilegios en la base; quitar la seguridad por filas a esas tablas.
- **Consecuencias:** ese módulo es código sensible: cada consulta nueva allí se revisa como cambio de seguridad.
- **Origen:** ADR-014, ADR-017, diseño de la recepción.
