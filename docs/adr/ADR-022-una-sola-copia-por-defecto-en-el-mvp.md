# ADR-022 · Una sola copia por defecto en el MVP

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** SGI-SDD-001

- **Contexto:** hay una cuenta gratuita por proveedor; con dos copias el espacio útil baja de 45 GB a unos 22 GB.
- **Decisión:** cada original se guarda una vez, verificado, en la cuenta con más espacio libre; `RAG_COPIAS=2` devuelve la doble copia. Reemplaza la doble copia obligatoria de ADR-006 y de RQF-02 mientras dure el MVP.
- **Descartadas:** mantener dos copias; pagar almacenamiento (D3-O, más adelante).
- **Consecuencias:** si se pierde o cierran una cuenta, se pierden sus archivos salvo que estén en el respaldo en disco (ADR-021). Subir a 2 después no duplica solo lo ya guardado. Desde la interfaz del bot, la administración elige 1 o 2 en cada espacio; `RAG_COPIAS` queda como valor inicial.
- **Origen:** decisión del dueño del 11-dic-2026.
