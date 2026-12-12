# ADR-029 · Lo entendido se guarda como texto en la base, con su propia cola

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** diseño del ciclo básico, aprobado por la persona (`docs/superpowers/specs/2026-12-11-ciclo-basico-design.md`)

- **Contexto:** para encontrar un archivo por lo que dice hay que guardar ese contenido; transcribir y leer con IA gratuita tarda, falla por cupo y no puede frenar la recepción; y del audio se quiere conservar solo la transcripción, sin perder nada.
- **Decisión:**
  - La descripción, el resumen y el texto (o la transcripción) van en la tabla `analisis`, por espacio y con seguridad por filas. **Sin cifrar**, para poder buscar en la base; los originales siguen cifrados en las nubes.
  - La misma tabla es la cola: se encola en la transacción que da el archivo por guardado y un trabajador aparte la atiende, con reintentos y un tope de intentos.
  - Las fotos y los PDF escaneados los lee el propio modelo: **no se instala un motor de OCR**. Word, Excel y texto plano se leen aquí, con topes de tamaño y de memoria.
  - Un audio se borra solo si dos escuchas (modelos distintos) coinciden y los tiempos cubren su duración; el texto se guarda antes de borrar.
  - Lo de un espacio sensible no se envía; la marca se comprueba justo antes de cada envío.
- **Descartadas:** cifrar el texto (no se podría buscar en la base); una cola externa (otro servicio que mantener, ADR-009); OCR local (memoria que el alojamiento gratuito no tiene); conservar siempre el audio (no es lo pedido).
- **Consecuencias:** quien acceda a la base lee el texto de los archivos; un audio borrado no se puede recuperar ni volver a transcribir; lo guardado antes de esta entrega no se analiza. Los espacios sensibles no se pueden buscar por contenido.
- **Origen:** RQF-07, RQF-08, RQF-13, RNF-30, AC-12, ADR-011, ADR-015.
