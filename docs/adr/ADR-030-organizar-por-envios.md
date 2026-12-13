# ADR-030 · Se organiza por envíos, y reutilizar o crear lo decide el núcleo

- **Estado:** Aceptado
- **Fecha:** 2026-12-12
- **Fuente:** diseño del ciclo básico, aprobado por la persona (`docs/superpowers/specs/2026-12-11-ciclo-basico-design.md`)

- **Contexto:** encontrar después depende de que cada cosa quede con título, fecha y temas, sin temas repetidos ni inventados. Un modelo gratuito se equivoca, copia lo que se le muestra y puede obedecer texto de un documento.
- **Decisión:**
  - Se organiza por **contexto**: lo que una persona envía seguido a un espacio. Se cierra con «✅ Terminar» o tras unos minutos sin envíos, y se procesa cuando ya se entendió todo lo suyo. Un pedido a la IA cada 25 archivos.
  - La IA solo propone JSON, que se valida. El núcleo decide: reutiliza por nombre, alias o errata antes de crear; lo parecido queda como propuesta; «lo dijo la persona» o «está escrito» se comprueba contra el envío; algo que ya existía y el envío no menciona no se asigna.
  - Organizar solo agrega (ADR-002): un archivo que vuelve a llegar no se vuelve a titular.
  - Solo se pregunta «¿es lo mismo?», una vez por envío; la respuesta se guarda como alias o como entidad aparte, y con eso basta para no volver a preguntar. `/deshacer` devuelve el último envío a como llegó y deja el valor anterior en un evento.
  - Lo de un espacio sensible queda como elemento con su nombre y la fecha de envío.
- **Descartadas:** organizar archivo por archivo (se pierde lo dicho una vez para todos); dejar que el modelo decida qué entidades crear o fusionar; carpetas fijas (ADR-003); base de grafos (ADR-004).
- **Consecuencias:** el aviso «Organizado» llega minutos después del envío; un tema dicho con palabras muy distintas puede no asignarse (preferible a asignar uno falso; las preguntas de la parte 2B lo recuperan). La calidad se mide con un corpus ficticio (`scripts/medir_organizacion.py`), fuera del CI.
- **Origen:** RQF-06, RQF-14, RQF-16 a RQF-18, AC-09, AC-14, DC-02, DC-03, ADR-015.
