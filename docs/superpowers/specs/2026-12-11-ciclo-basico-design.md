# Ciclo básico: entender, organizar, encontrar e informar — diseño

**Aprobado por la persona el 2026-12-11.** Reúne C03, C04, C05 y C06 y sigue las
iteraciones I2 a I5 del plan (SGI-PLAN-001). Lo que no diga este documento, lo mandan los
capítulos, el SDD y los ADR.

## Intención

El sistema ya recibe, conserva, cifra y entrega. Falta cerrar el ciclo: que **entienda** lo que
recibe, lo **organice** solo, permita **encontrarlo** pidiéndolo con palabras y **arme informes**
con fuentes. Telegram es sobre todo para incorporar; recuperar allí debe ser práctico, no el centro.

## Metas

Todo lo que narran los capítulos para ese ciclo (RQF-05 a RQF-37, RQF-41, RQF-42, RQF-48).

## No metas

- Mini App y panel web (para refinar después).
- Operación del sistema (I6) y piloto medido (I7). Las metas de calidad de C03, C05 y C06 se miden
  allí; aquí se prueban con material ficticio (PA-04).
- Video (RQF-09: se rechaza, como hoy).

## Maneras consideradas

| Manera | A favor | En contra |
| --- | --- | --- |
| **A. Por capas, en el orden del plan** | Cada entrega sirve sola; lo de abajo queda probado antes | El informe llega al final |
| B. Un hilo delgado de punta a punta y luego ampliar | El informe se ve pronto | Se rehace el modelo de datos al ampliar |
| C. Todo en una sola entrega | Una sola revisión | Demasiado grande para probar y revisar |

Se elige **A**: la persona pidió primero el ciclo completo de los capítulos.

## Entregas

| N.º | Entrega | La persona puede | Requisitos |
| --- | --- | --- | --- |
| 1 | **Entender** | Enviar un audio, foto o documento y encontrarlo por lo que dice | RQF-07 a 13, RNF-30, 31, 43, 44 |
| 2 | **Organizar** | Recibir «organizado», responder para corregir, contestar preguntas | RQF-05, 06, 14, 16 a 23, 41, 42 |
| 3 | **Encontrar** | Pedir con frases («las fotos del taller de julio», «¿cuándo es la evaluación?») | RQF-24 a 30, 48 |
| 4 | **Informar** | «Hazme el informe de julio con evidencias» y recibir Word, PDF, Excel o ZIP | RQF-31 a 36 |
| 5 | **Conectar Claude** | Consultar el archivo desde Claude, en solo lectura | RQF-37 |

Cada entrega lleva su plan, sus pruebas, su PR a `dev` y va a producción cuando la persona lo pida.

## Entrega 1 — Entender

**Claves y modelos.** `RAG_GEMINI_API_KEY_TRANSCRIBIR` (transcribir, describir, resumir) y
`RAG_GEMINI_API_KEY_ORGANIZAR` (clasificar, interpretar consultas, redactar, verificar). Si falta
una, se usa `RAG_GEMINI_API_KEY`. Las claves no se usan para sumar cupos de varias cuentas
(ADR-011). El modelo por tarea va en configuración. Medido el 2026-12-11 con material inventado:
`gemini-flash-lite-latest` respondió en 1 a 2 s y `gemini-flash-latest` en 30 a 40 s; se usa el
ligero para todo menos redactar.

**Por formato (C04 §6).**

| Formato | Cómo | Se guarda |
| --- | --- | --- |
| Audio y notas de voz | Gemini, con marcas de tiempo y comprobación de que cubre toda la duración | Transcripción |
| Foto o captura | Gemini: texto visible y descripción | Texto y descripción |
| PDF, con texto o escaneado | Gemini lo lee directo | Texto por página y resumen |
| Word, Excel, CSV, presentación | Lectura sin IA; la IA solo resume | Texto y resumen |
| Mensaje de texto que se quiere guardar | Tal cual | Elemento de texto |
| ZIP | Cada archivo como elemento contenido | Lo de cada uno |
| Con contraseña | Se pide, se usa una vez y no se guarda | — |
| Otro | Se conserva | Tarea «no soportada» |

**Cola.** La tabla `tarea` de hoy gana tipos (extraer, interpretar, organizar, indexar) y los
estados de C04 §4. Reintentos a 1, 5, 15 y 60 minutos y luego cada 6 horas. Idempotencia por
huella, procesador y versión: nada se procesa dos veces.

**Costo y cupo.** Cada llamada anota proveedor, modelo, tarea, fichas y costo (`uso_ia`). Al
agotarse el cupo o el tope, se sigue recibiendo y conservando y el análisis espera (RNF-44).

**Privacidad.** Un espacio **sensible** nunca va al nivel gratuito (DS-10): sus archivos se
conservan y se buscan por nombre y fecha, sin análisis, hasta tener un proveedor de pago. La
bienvenida avisa a cada persona de que lo no sensible se analiza con IA de Google. Los documentos
se entregan al modelo como datos delimitados; la respuesta es JSON validado y la IA no ejecuta
acciones (ADR-015).

**Lo que se ve.** «✅ Guardado» de siempre; «🔎 Analizado» al terminar. Al abrir un archivo se
ve su descripción o resumen. La búsqueda escrita mira también ese texto.

## Entrega 2 — Organizar

C05 completo: título, fecha, acontecimiento, dimensiones, entidades, relaciones y afirmaciones, con
confianza y evidencia. Paquete compacto sin IA (nunca el espacio entero). Reutilizar antes de crear.
Lo dicho por la persona se aplica; lo inferido claro se avisa; lo ambiguo se pregunta con botones,
como máximo una pregunta por envío. Versiones y contradicciones (AC-10, AC-11). Contextos de
conversación (AC-14). Intención del mensaje: incorporar, consultar, responder, corregir o instruir.
`/pendientes` y `/deshacer`. Las correcciones se guardan y se usan después.

## Entrega 3 — Encontrar

C03 completo: la frase se vuelve una consulta estructurada validada contra las entidades que
existen; se filtra en SQL, se ordena con texto en español y significado (pgvector, RRF) y se
expande por relaciones. R1 a R6. Entrega: hasta 5 sueltos; más, en ZIP; con más de 30, resumen y
pregunta. Los datos se responden citando la fuente. «Mis archivos» gana navegar por tema.

## Entrega 4 — Informar

C06 completo: estructura, recuperación por sección, redacción con citas por identificador,
verificación y entrega. Word, PDF, Excel y ZIP con índice y originales verificados (ADR-013).
Plantillas enviadas como archivo o descritas. Cada resultado queda registrado y versionado.

## Entrega 5 — Conectar Claude

Servidor MCP de solo lectura, con clave por espacio, registrado (ADR-012, RQF-37).

## Datos

Tablas nuevas, todas con `espacio_id` y seguridad por filas (ADR-014): `extraccion`, `fragmento`,
`dimension`, `entidad`, `relacion`, `afirmacion`, `pregunta`, `aclaracion`, `resultado`, `uso_ia`.
Vaciar o borrar un espacio y depurar un archivo **borran también todo lo derivado** (ADR-026).

El texto extraído queda en la base **sin el cifrado de los originales** (ADR-007 cubre archivos):
es la condición para buscar en él. Queda protegido por la seguridad por filas y el cifrado del
proveedor de la base. Se registrará en un ADR nuevo.

## Lo que necesita permiso antes de instalar

| Qué | Para qué | Cuándo |
| --- | --- | --- |
| `python-docx`, `openpyxl` | Leer Word y Excel (y luego generarlos) | Entrega 1 |
| `pgvector` en el PostgreSQL local | Probar la búsqueda por significado (Neon ya lo ofrece) | Entrega 3 |
| `weasyprint` | Generar PDF | Entrega 4 |
| Variables de las claves en Render | Las pone la persona en el panel | Al publicar la Entrega 1 |

No se instala lector de texto en imágenes: Gemini lee los PDF escaneados. Cambia lo previsto en
C10 para ahorrar memoria en Render; se registrará en el ADR.

## Decisiones (de la persona, 2026-12-11)

1. **Audios: queda solo la transcripción** (AC-12). El audio se borra únicamente cuando la
   transcripción pasa la verificación; por eso debe salir bien. Si no la pasa, o no se puede
   transcribir (espacio sensible, sin cupo, sin voz), **el audio se conserva**.
2. **Sensible sin proveedor de pago:** se queda sin análisis.
3. **Texto extraído sin cifrado propio**, como se explica en «Datos».

### Cuándo una transcripción se da por buena

1. El modelo no la cortó (terminó por sí mismo, no por el límite de salida).
2. Sus marcas de tiempo cubren la duración real del audio, sin huecos largos al principio,
   al medio ni al final.
3. No está vacía ni es una repetición en bucle, y lo que no se entendió va marcado; con
   demasiado marcado, no se da por buena.
4. Una segunda escucha independiente coincide con la primera en la gran mayoría de las palabras.

El borrado queda como evento (qué audio, cuándo y con qué comprobaciones) y la persona lo ve en
el aviso «📝 Transcrito».

## Pruebas

Cada requisito con su identificador (PA-01). La IA tiene un doble en las pruebas; el CI nunca llama
a Google. Una prueba de humo aparte, a mano, usa la clave real con material inventado.

## A criterio de quien construye

Nombres de módulos y columnas, textos de los mensajes y tamaños de fragmento, dentro de lo que
dicen los capítulos.
