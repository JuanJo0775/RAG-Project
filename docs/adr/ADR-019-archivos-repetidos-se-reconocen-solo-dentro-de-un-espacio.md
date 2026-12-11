# ADR-019 · Archivos repetidos: se reconocen solo dentro de un espacio

- **Estado:** Aceptado
- **Fecha:** 2026-12-07
- **Fuente:** SGI-SDD-001

- **Contexto:** C01 (caso 14) pedía guardar una sola vez un archivo presente en dos espacios; ADR-014 exige que todo registro lleve espacio.
- **Decisión:** la huella es única dentro de cada espacio. Cada espacio tiene su clave y su objeto.
- **Descartadas:** una tabla global de archivos sin seguridad por filas.
- **Consecuencias:** un archivo en dos espacios ocupa el doble; ningún espacio puede deducir qué tiene otro. RQF-03 se cumple por espacio.
- **Origen:** AC-23, ADR-014, diseño del almacén.
