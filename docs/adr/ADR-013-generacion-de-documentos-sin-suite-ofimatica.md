# ADR-013 · Generación de documentos sin suite ofimática

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** Word, PDF, Excel y ZIP en 512 MB.
- **Decisión:** python-docx, openpyxl, WeasyPrint, zipfile; presentaciones en PDF.
- **Descartadas:** LibreOffice en el servidor; PowerPoint.
- **Consecuencias:** ligero y portable; plantillas de PDF en HTML y de Word con marcadores.
- **Origen:** DG-01, DT-07.
