# SGI-BASE-001 · Capítulo 1: Modelo de información

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 1 — Modelo de información |
| Estado | Cerrado (04-dic-2026) |
| Actividad del maestro | 21.1 |

## 1. Propósito y alcance

Este capítulo define cómo se representa la información del sistema: qué unidades existen, cómo se identifican, cómo se relacionan, cómo evolucionan y cómo se rastrea su origen. Desarrolla la actividad 21.1 del documento maestro y sus secciones 4.2, 5, 6 y 7.

- **Lugar en la documentación (AC-08):** el documento maestro SGI-BASE-001 reúne visión, requisitos, decisiones y versiones; los capítulos detallan cada tema. Cuando todos los capítulos estén cerrados se consolida un único SDD, y de él salen los ADR y los requisitos funcionales y no funcionales.
- **Sin tecnologías (AC-07):** no se nombran bases de datos, formatos ni herramientas. La sección 11 fija los requisitos que cualquier representación física deberá cumplir.
- **Capítulos que lo usan:** Capítulo 2 (almacenamiento) usará archivos y versiones para estimar volumen; Capítulo 3 (recuperación) usará fragmentos, dimensiones y relaciones.

Las referencias del tipo "3.1.4" o "AC-02" remiten al documento maestro. Los nombres entre `comillas de código` son identificadores de trabajo, no definitivos.

## 2. Principios del modelo

El modelo separa tres cosas: lo que se recibió (no cambia nunca), lo que el sistema interpreta (revisable) y lo que el usuario confirma (autoritativo).

1. **Los originales son permanentes (AC-04).** Un archivo recibido no se modifica ni se elimina durante el uso normal; solo el usuario puede borrarlo en una depuración periódica (AC-15). Del audio, el original es su transcripción exacta (AC-12, sección 12). Cambian su descripción, sus relaciones, su estado y su vigencia.
2. **Identidad lógica separada del archivo.** "La planeación de la unidad 2" es un elemento con versiones; cada versión apunta a un archivo distinto.
3. **Extraer no es interpretar.** El texto obtenido de un PDF o un OCR es una extracción; una descripción o clasificación hecha por IA es una interpretación. Se guardan y se presentan de forma distinta (4.1 y 4.2).
4. **Todo derivado es regenerable y queda registrado** con el procesador, su versión y su configuración. Reprocesar crea un derivado nuevo junto al anterior.
5. **La organización nace vacía y crece con la información (AC-01, AC-02).** No hay categorías predefinidas. Las dimensiones de clasificación y sus valores se crean cuando aparecen.
6. **Toda interpretación tiene autor, confianza y estado.** Lo que propone el sistema no es un hecho hasta que se confirma por regla o por el usuario.
7. **Cambiar no es borrar (AC-05).** Una modificación crea una nueva versión o una nueva afirmación; la anterior queda como histórica y consultable.
8. **Todo pertenece a un espacio.** Aunque el piloto tenga uno solo, cada registro lleva su espacio desde el inicio (10.5).
9. **Se busca en fragmentos, se entrega el original.** La búsqueda opera sobre partes localizables; el resultado entrega el archivo original y la ubicación exacta (8.3).

## 3. Conceptos núcleo

El modelo tiene diecinueve conceptos en seis capas, más el contexto de conversación descrito en la sección 12. Cubren la lista de la actividad 21.1 y los objetos de 4.2; la columna "Origen" indica dónde se pide cada uno en el documento maestro.

| Capa | Concepto | Qué es | Ejemplo | Origen |
| --- | --- | --- | --- | --- |
| Contexto | Espacio `espacio` | Conjunto lógico aislado de información. Nace vacío, solo con una descripción de su propósito. | "Mi trabajo como docente en 2026" | 10.4, AC-01 |
| Contexto | Usuario `usuario` | Identidad de quien interactúa. | Juanjo | 10.4 |
| Contexto | Permiso `permiso` | Qué operaciones puede hacer un usuario en un espacio. | Consultar, incorporar, exportar | 10.4, 14.2 |
| Recepción | Recepción `recepcion` | Registro de un envío: texto y 0..n archivos, con estados de recepción, conservación y procesamiento. | Mensaje con una foto, un PDF y el texto "12 de julio, clase de castellano" | 3.1.2 |
| Recepción | Tarea `tarea` | Trabajo pendiente o hecho sobre algo recibido: conservar, extraer, interpretar, clasificar. | OCR de la página 3; fallido, reintento 2 | 13.5, 15.5 |
| Contenido | Archivo `archivo` | Los bytes de un original, identificados por una huella de su contenido. Permanente. | JPEG de 2,1 MB | 3.1.3, 14.4 |
| Contenido | Elemento `elemento` | Lo que el usuario reconoce y pide por nombre. Identidad estable entre versiones. | "Taller de comprensión lectora" | 6.3 |
| Contenido | Versión `version` | Estado de un elemento en un momento; apunta a un archivo o a un texto. | v1 y v2 de la planeación | 6.3, AC-05 |
| Contenido | Extracción `extraccion` | Texto o datos obtenidos de una versión sin interpretar: texto del PDF, OCR, transcripción, tablas. | Transcripción de un audio con marcas de tiempo | 4.1, 4.2 |
| Contenido | Interpretación `interpretacion` | Descripción o análisis generado por un modelo. Nunca se presenta como transcripción exacta. | "Estudiantes trabajando en grupos con fichas" | 4.1, 4.2 |
| Contenido | Fragmento `fragmento` | Parte localizable de una versión o de su extracción. Unidad de búsqueda y de cita. | Página 4; transcripción 01:20 a 01:55; hoja "Notas" | 6.2, 9.4 |
| Conocimiento | Dimensión `dimension` | Eje de organización descubierto en el espacio. | Asignatura; tipo de actividad; grupo | AC-02, 5.1 |
| Conocimiento | Entidad `entidad` | Algo identificable que aparece en varias fuentes. Puede ser valor de una dimensión. | "Castellano" (asignatura); "taller" (tipo); "actividad del 12-jul" | 5.3 |
| Conocimiento | Afirmación `afirmacion` | Proposición concreta respaldada por un fragmento, con fecha, contexto y vigencia. | "La evaluación de la unidad 2 es el 20-ago" | 6.1, 7 |
| Conocimiento | Relación `relacion` | Asociación tipada entre dos conceptos, con autor, confianza, estado y evidencia. | Foto *es evidencia de* actividad del 12-jul | 5.4 |
| Conocimiento | Aclaración `aclaracion` | Respuesta del usuario a una pregunta del sistema, guardada para no repetirla y para justificar decisiones. | "La v2 reemplaza a la v1" | 5.5, 7.5 |
| Salida | Resultado `resultado` | Producto generado bajo demanda, con su solicitud y sus fuentes. | Informe del periodo, matriz, rúbrica | 6.6, 9 |
| Salida | Exportación `exportacion` | Paquete entregado: resultados, originales y referencias, cada archivo ligado a su registro. | ZIP con informe y evidencias | 9.5 |
| Registro | Evento `evento` | Registro inmutable de cada cambio: quién, qué, cuándo, valor anterior y nuevo, motivo y fuente. | "Se marcó la v1 como histórica" | 6.3, 15.4 |

### Distinciones que evitan errores

- **Recepción ≠ elemento.** Un mensaje con una foto y un PDF es una recepción que produce dos elementos. El mismo PDF enviado dos veces es dos recepciones de un elemento.
- **Archivo ≠ versión.** Los bytes se guardan una vez aunque varias versiones o espacios los usen.
- **Dimensión ≠ entidad.** "Asignatura" es una dimensión; "castellano" es una entidad que toma un valor en ella.
- **"Fuente" y "contradicción" no son conceptos propios.** Fuente es el papel que cumple un elemento o fragmento cuando respalda algo; contradicción es un tipo de relación entre afirmaciones (sección 8). Ambos están en la lista de 21.1 y quedan cubiertos así.

## 4. Cómo se relacionan

Una recepción crea versiones de elementos; cada versión apunta a un archivo original que nunca cambia. Extracciones, fragmentos y afirmaciones describen ese contenido; dimensiones y entidades lo organizan; los resultados lo citan.

```text
ESPACIO (nace vacío, con la descripción de su propósito; todo pertenece a uno)

  Dimensión  <--valor de--  Entidad                         Resultado
                               ^                                |
                               | relaciones tipadas             | cita
                               |                                v
                            Elemento                        Afirmación
                               |                                ^
                               | 1..n versiones                 | respalda
                               v                                |
  Recepción  ----crea---->  Versión  --se procesa-->  Extracción  --se divide-->  Fragmento
                               |                    e interpretación
                               | apunta a
                               v
                        ARCHIVO ORIGINAL (permanente, por huella)

EVENTO (registro inmutable de cada cambio en cualquier concepto)
```

Se busca en fragmentos, entidades y relaciones; se entrega el archivo original. Tareas y aclaraciones no aparecen para no recargar el dibujo: las tareas cuelgan de la recepción y las aclaraciones de las relaciones que resuelven.

## 5. Clasificación multidimensional desde un espacio vacío

Un elemento no se guarda "en" un lugar: se relaciona a la vez con una fecha, un acontecimiento y varias dimensiones que el espacio va descubriendo (AC-01, AC-02).

### Ejemplo trabajado

El usuario envía: *"12 de julio de 2026: se hizo la actividad de lectura en la clase de castellano"*, con una foto y el PDF del taller. El espacio tiene como único contexto "mi trabajo como docente".

| Qué crea el sistema | Concepto | Detalle |
| --- | --- | --- |
| El envío | Recepción | Texto + 2 archivos |
| La foto y el taller | 2 elementos, cada uno con versión 1 | Originales conservados antes de procesar |
| "Actividad de lectura del 12-jul" | Entidad de tipo acontecimiento | Fecha de acontecimiento 2026-07-12, precisión día |
| "Asignatura" y "tipo de actividad" | 2 dimensiones nuevas | Propuestas a partir del texto y del contexto del espacio |
| "Castellano" y "taller" | 2 entidades, valores de esas dimensiones | Nombradas por el usuario |
| Foto *es evidencia de* la actividad | Relación | Autor: sistema, apoyada en el texto del usuario |
| Taller *es material de* la actividad | Relación | Ídem |
| Actividad *pertenece a* castellano; *es de tipo* taller | Relaciones | Ídem |

Con esto, "fotos de castellano de julio", "todos los talleres" o "qué se hizo el 12 de julio" se resuelven por relaciones, sin carpetas. La segunda vez que llegue algo de castellano, la entidad ya existe y solo se relaciona.

### Cómo nacen las dimensiones

- El sistema compara lo recibido con la descripción del espacio y con las dimensiones y entidades ya existentes.
- Si el usuario nombra algo explícitamente ("clase de castellano"), se usa ese nombre.
- Si un valor nuevo podría ser uno existente con otro nombre ("español" y "castellano"), se propone como alias, no como entidad nueva.
- Las dimensiones son del espacio, no globales: otro espacio puede tener "cliente" y "fase" en lugar de "asignatura".

### Cuándo preguntar (AC-03, AC-09)

No hay un umbral único: depende de qué se decide y de cuánto cuesta equivocarse. Hay dos formas de intervención:

- **Pregunta:** la decisión queda en espera hasta que el usuario responde. La información ya está conservada; solo la relación en duda queda como propuesta.
- **Aviso:** el sistema decide y lo informa en una línea dentro de la confirmación de recepción que ya envía (paso 10 del flujo de captura). Ejemplo: "Guardado · castellano · taller · actividad del 12-jul". No hace llamadas adicionales a la IA ni crea una capa de retroalimentación: si algo está mal, el usuario lo corrige con un mensaje normal, que se trata como corrección (sección 12).

| Decisión | Comportamiento por defecto | Por qué |
| --- | --- | --- |
| Relacionar con algo que el usuario nombró | Automático, se refleja en el aviso | La evidencia es explícita |
| Relacionar con algo inferido, con una sola candidata clara | Aviso | Error barato de corregir |
| Relacionar con algo inferido, con varias candidatas comparables | Pregunta | Error difícil de notar después |
| Crear una dimensión o una entidad nueva | Aviso | Cambia la estructura del espacio; el usuario debe poder verlo |
| Tratar dos nombres como la misma entidad | Pregunta | Una fusión equivocada mezcla información (5.3) |
| Marcar algo como nueva versión de un elemento existente | Pregunta, salvo que el usuario lo diga | Cambia qué es lo vigente |
| Fecha de acontecimiento ambigua | Se guarda con su precisión; pregunta solo si un resultado la necesita | Evita preguntas innecesarias |
| Posible contradicción | Según la sección 8 | Depende de si es evolución o incompatibilidad |

Cada respuesta a una pregunta se guarda como aclaración, para no volver a preguntar lo mismo. Si varias preguntas se acumulan, se agrupan en un solo mensaje para no interrumpir en cada envío.

## 6. Identidad, duplicados e idempotencia

Cada concepto tiene una clave que permite repetir una operación sin duplicar nada (13.6).

| Concepto | Clave de idempotencia |
| --- | --- |
| Recepción | Canal + conversación + identificador del mensaje en el canal |
| Archivo | Huella criptográfica del contenido |
| Extracción e interpretación | Huella del archivo + procesador + versión del procesador + configuración |
| Fragmento | Extracción o versión de origen + localizador |
| Evento | Identificador de la operación que lo originó |
| Demás conceptos | Se crean por decisión; un identificador interno único |

La clave de extracción cumple 4.3: el mismo archivo con el mismo procesador no se procesa dos veces, y cambiar de procesador crea una extracción nueva sin borrar la anterior.

### Los cinco casos de 3.1.4

| Caso | Tratamiento |
| --- | --- |
| Archivo binariamente idéntico | Misma huella: no se guardan bytes nuevos. Se registra la recepción y se relaciona con el elemento existente. |
| Nombre distinto, contenido idéntico | Igual al anterior; el nuevo nombre se guarda como dato de la recepción. |
| Documento modificado | Se propone como nueva versión del elemento existente (pregunta, sección 5). |
| Copia con diferencias menores (recompresión, reexportación) | Se detecta por similitud y se propone la relación *posible duplicado de*. Ambos archivos se conservan. |
| Dos documentos distintos sobre el mismo acontecimiento | No es duplicado: dos elementos relacionados con la misma entidad. |

Ningún caso elimina un original (AC-04). Un riesgo a validar en el canal: algunos canales recomprimen las imágenes enviadas como foto, y entonces el original conservado ya no es el del dispositivo.

## 7. Versiones, evolución y tiempo

Toda modificación se registra como evolución: la versión anterior pasa a histórica, la nueva queda vigente y la relación entre ambas explica qué cambió (AC-05).

### Ejemplo

En julio se envía la planeación de la unidad 2; en agosto llega una planeación de la misma unidad con otra fecha de evaluación. El resultado es un elemento "Planeación unidad 2" con dos versiones: v1 (histórica, julio) y v2 (vigente, agosto). Las afirmaciones "evaluación el 15-ago" y "evaluación el 22-ago" quedan unidas por *sustituye a*. Nada se borra y se puede responder "¿qué se había planeado en julio?".

### Las siete operaciones de 6.3

| Operación | Representación | Efecto en la vigencia |
| --- | --- | --- |
| Creación inicial | Elemento + versión 1 | Vigente |
| Modificación | Nueva versión del mismo elemento | La nueva es vigente; la anterior, histórica |
| Corrección | Evento que cambia un dato o una relación mal registrada, con valor anterior y motivo | El dato corregido reemplaza al erróneo; el erróneo queda en el evento |
| Ampliación | Nuevo elemento con relación *amplía a* | Ambos vigentes |
| Sustitución | Relación *sustituye a* entre elementos o afirmaciones distintos | El sustituido pasa a sustituido |
| Anulación o retiro | Marca de estado con fecha, motivo y fuente; el original permanece (AC-04) | Retirado, consultable como histórico |
| Depuración | El usuario borra el archivo en una depuración periódica; se conservan su descripción, su huella y su historial salvo que pida borrarlos (AC-15) | Depurado: se sabe que existió, el archivo ya no está |
| Restauración | Evento que devuelve el estado anterior | Vuelve a vigente |

La diferencia entre corrección y modificación es importante: una corrección dice "esto estaba mal registrado"; una modificación dice "esto cambió en el mundo". Solo la segunda deja una versión histórica válida.

### Tres tiempos (6.4)

- **Tiempo de acontecimiento:** cuándo ocurrió lo descrito. Lleva precisión (día, mes, año, aproximada) y origen (sección 12, caso 12), porque muchas fuentes no la dan exacta.
- **Tiempo de registro:** cuándo el sistema recibió o decidió algo. Lo dan la recepción y los eventos.
- **Tiempo de validez:** desde y hasta cuándo una afirmación o versión se considera vigente.

Con los tres se responden dos preguntas distintas: "¿qué sabía el sistema el 1 de agosto?" (por registro) y "¿qué estaba vigente el 1 de agosto?" (por validez). La sección 6.5 del maestro pide ambas.

## 8. Afirmaciones, contradicciones y vigencia

Las contradicciones se detectan entre afirmaciones, no entre archivos, y nunca se resuelven eliminando una fuente (sección 7 del maestro).

### Qué se extrae como afirmación (AC-10)

Extraer cada frase como afirmación gastaría tokens sin criterio; extraerlas solo bajo demanda detectaría las contradicciones tarde. El punto medio aprovecha lo que la clasificación ya produce:

1. **Al incorporar, solo donde hay solapamiento.** La clasificación ya identifica entidades, acontecimientos y fechas. Si lo nuevo comparte entidad o acontecimiento con algo existente (la misma actividad, la misma planeación), se comparan solo esos elementos. Si no comparte nada, no se compara.
2. **Solo datos sensibles a la vigencia.** En esa comparación se extraen fechas, plazos, decisiones, estados y valores; no resúmenes ni descripciones.
3. **Al llegar una nueva versión.** Se registran las afirmaciones que cambiaron entre una versión y otra.
4. **Al generar un resultado.** Antes de afirmar algo en un informe, se verifica que no tenga una contradicción abierta.

El costo crece con lo que se repite, no con todo lo que se sube. Queda sin cubrir el caso de dos elementos que no comparten ninguna entidad pero se contradicen; se asume como riesgo aceptado y se revisará con datos del piloto.

### De diferencia a relación (7.2)

| Situación | Relación o marca | Ambas fuentes se conservan |
| --- | --- | --- |
| Contradicción real | *contradice a*, estado sin resolver | Sí |
| Cambio temporal | *sustituye a*, con fechas de validez | Sí |
| Corrección | *corrige a* | Sí |
| Ampliación | *amplía a* | Sí |
| Diferencia de contexto | Ninguna: las afirmaciones tienen contextos distintos | Sí |
| Duplicación | *posible duplicado de* | Sí |
| Incertidumbre o fuente insuficiente | Afirmación con estado no confirmada | Sí |

### Estados de vigencia (7.4)

Cada afirmación y cada versión tiene uno: vigente, histórica, sustituida, descartada, pendiente de validación, en contradicción o vigencia desconocida.

### Autoridad de las fuentes (AC-11)

La vigencia no se decide solo por la fecha. Cada afirmación guarda el tipo de su fuente, y ante un conflicto prevalece la de mayor autoridad:

1. **Confirmación o corrección del usuario.** Si un documento dice una fecha y el usuario confirma otra, prevalece la del usuario. Si no dice nada o confirma la del documento, queda la del documento.
2. **Originales subidos:** documentos, fotos y demás archivos.
3. **Notas y mensajes** enviados por el usuario, incluidas las transcripciones de audio.
4. **Interpretaciones del sistema:** descripciones de imágenes, lecturas de documentos y conciliaciones hechas por la IA.

Entre fuentes del mismo nivel, la autoridad no basta: se aplica la sección 7 (¿es evolución o contradicción?) y, si no hay regla clara, se pregunta. La respuesta se guarda como aclaración y se cita como motivo del cambio (7.5 y 7.6).

## 9. Procedencia y trazabilidad

Desde cualquier frase de un resultado se debe poder llegar al fragmento que la respalda, al archivo original y a quien hizo cada paso. Responde las seis preguntas de 6.2.

### Cadena de procedencia, del resultado al origen

1. **Resultado** → guarda la solicitud original, las instrucciones, la plantilla si la hubo y las fuentes usadas con su versión exacta (6.6).
2. **Fragmento** → dice en qué parte está: página, sección, rango de tiempo, región de imagen, hoja o celda.
3. **Extracción o interpretación** → dice cómo se obtuvo: procesador, versión, configuración, fecha, y si fue extracción directa o interpretación por IA.
4. **Versión** → apunta al archivo y a la recepción que lo trajo.
5. **Recepción** → guarda canal, remitente, fecha y el mensaje original.

### Ciclo de vida de lo que propone el sistema

Relaciones, entidades nuevas, dimensiones y afirmaciones creadas por el sistema pasan por estos estados:

- **Propuesta:** creada con una confianza entre 0 y 1 y la evidencia que la apoya.
- **Confirmada:** aceptada por regla (sección 5) o por el usuario.
- **Rechazada:** descartada por el usuario. Se conserva para no volver a proponerla.
- **Reemplazada:** sustituida por una posterior.

### Vocabulario de relaciones

Los doce tipos de 5.4, más cinco propuestos en este capítulo (marcados). Es una lista cerrada: el sistema no inventa tipos nuevos sin una decisión de diseño.

| Tipo | Ejemplo |
| --- | --- |
| Pertenece a | Actividad pertenece a castellano |
| Hace referencia a | Documento hace referencia a una entidad |
| Es evidencia de | Foto es evidencia de la actividad del 12-jul |
| Es versión de | Versión 2 es versión del elemento |
| Sustituye a | Afirmación de agosto sustituye a la de julio |
| Corrige a | Dato corregido corrige al erróneo |
| Amplía a | Anexo amplía el informe |
| Contradice a | Dos fechas incompatibles para lo mismo |
| Se deriva de | Extracción se deriva de una versión |
| Está relacionado con | Vínculo genérico, con motivo obligatorio |
| Ocurrió durante | Actividad ocurrió durante el primer periodo |
| Fue producido por | Resultado fue producido por una solicitud |
| Es de tipo *(propuesta)* | Actividad es de tipo taller |
| Es material de *(propuesta)* | PDF del taller es material de la actividad |
| Usa como fuente *(propuesta)* | Informe usa como fuente un fragmento |
| Posible duplicado de *(propuesta)* | Foto recomprimida, posible duplicado de la original |
| Contenido en *(propuesta)* | Archivo extraído de un ZIP, contenido en ese ZIP |

## 10. Metadatos mínimos

Son los datos sin los cuales algún requisito del maestro no se cumple; el resto es opcional y extensible, como pide 5.2. Todos los conceptos llevan además identificador, espacio, fecha de creación y autor.

| Concepto | Datos obligatorios | Requisito que cubre |
| --- | --- | --- |
| Espacio | Nombre, descripción del propósito | AC-01 |
| Recepción | Canal, identificador del mensaje en el canal, remitente, fecha, texto, intención, contexto de conversación, estados de recepción, conservación y procesamiento | 3.1.2, AC-14 |
| Tarea | Tipo, objetivo, estado (incluye "no soportado"), intentos, último error, costo aproximado | 13.5, 15.4 |
| Archivo | Huella, tamaño, formato detectado, ubicaciones, última verificación de integridad | 3.1.3, 14.4 |
| Elemento | Tipo (imagen, audio, documento, tabla, texto…), título, fecha de acontecimiento con precisión y origen, estado de vigencia, versión vigente, restricción de procesamiento | 5.2, 7.4, 14.6 |
| Versión | Elemento, número, archivo o texto, nombre original, recepción, operación que la creó (sección 7), versión base | 6.3, 13.7 |
| Extracción e interpretación | Versión de origen, tipo, procesador y versión, configuración, idioma, estado | 4.2, 4.3 |
| Fragmento | Origen, localizador, texto o datos, orden | 6.2, 9.4 |
| Dimensión | Nombre, descripción, estado (propuesta o confirmada) | AC-02 |
| Entidad | Nombre, alias, dimensión si es un valor, tipo, fecha si es un acontecimiento, entidad en que se fusionó | 5.3 |
| Afirmación | Enunciado, fragmento que la respalda, tipo de fuente, contexto, validez desde y hasta, estado de vigencia | 6.1, 7.4 |
| Relación | Origen, destino, tipo, estado, confianza, evidencia, motivo | 5.4 |
| Aclaración | Pregunta, respuesta, decisiones que afectó | 5.5, 7.5 |
| Resultado | Solicitud, instrucciones, plantilla, fuentes con versión, procesador, archivo generado | 6.6 |
| Exportación | Resultados y originales incluidos, registro de origen de cada archivo | 9.5 |
| Evento | Fecha, actor, acción, objetivo, valor anterior y nuevo, motivo, fuente | 6.3 |

La descripción de cada dimensión y los alias de cada entidad son lo que el sistema compara para no crear duplicados con nombres parecidos (20.3).

## 11. Requisitos para la representación física

Este capítulo no elige tecnología (AC-07). Fija qué debe cumplir cualquier implementación de este modelo, para que el Capítulo 2 y la selección tecnológica (21.5) puedan evaluar alternativas contra criterios concretos.

| Id | Requisito | Origen |
| --- | --- | --- |
| RF-01 | Los originales se direccionan por su huella de contenido: la misma huella lleva al mismo archivo en cualquier ubicación. | 3.1.4, 14.4 |
| RF-02 | Los originales se escriben una vez y no se modifican; solo se eliminan en una depuración confirmada por el usuario (AC-15). Del audio, el original es su transcripción exacta (AC-12). | AC-04, AC-15 |
| RF-03 | Las seis capas lógicas (originales, datos estructurados, extracciones, índices, resultados, eventos) pueden residir en tecnologías distintas o en la misma, sin cambiar el modelo. | 12.3 |
| RF-04 | Los índices se pueden reconstruir por completo a partir de los demás datos. | 15.5 |
| RF-05 | Los datos estructurados se pueden exportar completos a un formato abierto y documentado. | 15.6 |
| RF-06 | Las consultas pueden filtrar por espacio sin excepción posible. | 10.5 |
| RF-07 | Se puede consultar el estado de los datos en una fecha pasada, por registro y por validez. | 6.5 |
| RF-08 | Una operación repetida con la misma clave no crea registros nuevos. | 13.6 |
| RF-09 | Las relaciones se consultan en ambos sentidos y por varios saltos (actividad → evidencias → archivos). | 8.5 |
| RF-10 | La ubicación física de un archivo puede cambiar o multiplicarse sin cambiar su identidad. | 12.4, 13 |

## 12. Casos límite

Revisión del capítulo contra el documento maestro: catorce situaciones que se exigen y su tratamiento. Cada una se resuelve con los conceptos existentes; donde hace falta un dato o una relación nueva, se indica.

### Qué es lo que llega

| Caso | Tratamiento | Cambio al modelo |
| --- | --- | --- |
| 1. El mensaje no es información sino una consulta, una respuesta a una pregunta, una corrección o una instrucción ("lo anterior es de matemáticas") | Toda recepción se registra, pero se le asigna una **intención**: incorporar, consultar, responder, corregir o instruir. Solo "incorporar" crea elementos; una consulta queda como solicitud de un resultado (6.6). Un mensaje puede tener varias intenciones. | Dato `intencion` en la recepción |
| 2. Texto sin archivo ("hoy se canceló la salida") | Elemento de tipo texto con su versión; es fuente de nivel 3 en la autoridad (sección 8). | Ninguno |
| 3. Varios mensajes forman una unidad (cinco fotos sueltas y después "todo esto es del taller del 12") | Las recepciones cercanas en el tiempo forman un **contexto de conversación**; un mensaje que dice "esto" o "lo anterior" se aplica al contexto abierto. Una referencia ambigua genera pregunta. | Concepto `contexto_conversacion`; se cierra tras unos minutos sin actividad (parámetro configurable) o al empezar claramente otro tema (AC-14) |
| 4. Archivo contenedor (ZIP) | El ZIP se conserva como original. Cada archivo interno se vuelve un elemento propio, unido al ZIP por la relación *contenido en*. | Relación nueva *contenido en* |
| 5. Documento compuesto (PDF con imágenes, presentación) | No se separa en elementos por defecto; las imágenes internas son fragmentos (página, región). Se separan solo si el usuario las pide como archivos. | Ninguno |
| 6. Formato no soportado todavía | Se conserva el original; su tarea queda en estado "no soportado" y se reprocesa cuando exista el procesador (3.1.1). | Estado nuevo de tarea |
| 7. Video | Fuera de alcance (AC-13): interpretar su contenido no se justifica. Si llega, no se incorpora y la confirmación lo indica. | Ninguno |

### Cómo cambia lo que ya existe

| Caso | Tratamiento | Cambio al modelo |
| --- | --- | --- |
| 8. El usuario corrige una clasificación ("eso no es de castellano, es de inglés") | La relación anterior pasa a rechazada, la nueva entra confirmada y un evento registra ambas con el mensaje como motivo. Nunca toca el original (5.5). | Ninguno |
| 9. Dos usuarios modifican el mismo elemento a la vez (fase 4) | Cada versión guarda de qué versión partió. Si dos parten de la misma, ambas se conservan, se marca *conflicto de versión* y se pregunta cuál queda vigente (13.7). | Dato `version_base` en la versión |
| 10. Se retira un elemento que ya usó un informe | El elemento queda retirado; el informe conserva la referencia y la muestra como retirada (14.5). | Ninguno |
| 11. El usuario reenvía un resultado que generó el sistema | Se reconoce por su huella y se relaciona con el resultado original. Si se incorpora, su autoridad es de nivel 4, no de original. | Ninguno |

### Datos del contenido

| Caso | Tratamiento | Cambio al modelo |
| --- | --- | --- |
| 12. La fecha sale de varias partes (metadatos de la foto, texto del usuario, contenido del documento, fecha de recepción) | Se guarda de dónde salió la fecha. Si las fuentes difieren, se aplica la autoridad de la sección 8: lo que dice el usuario prevalece sobre los metadatos de la cámara. | Dato `origen_fecha` |
| 13. Información que no debe salir del equipo (14.6) | Cada elemento puede marcarse con una restricción de procesamiento: solo procesadores locales. Se hereda a sus extracciones. | Dato `restriccion_procesamiento` |
| 14. El mismo archivo en dos espacios | Los bytes se guardan una vez, pero la deduplicación es interna: un espacio nunca puede deducir que otro tiene el mismo archivo (10.5). | Requisito sobre RF-01 y RF-06. **Cambio (07-dic-2026, AC-23, ADR-019):** se guarda una vez por espacio, no una vez en total. |

### Audio: el original es su transcripción (AC-12)

Una transcripción exacta contiene la misma información que el audio con mucho menos peso, así que es lo que se conserva como original. Para no perder nada por un fallo:

1. El archivo de audio se guarda temporalmente, como cualquier entrada (3.1.3).
2. Se transcribe con marcas de tiempo.
3. Se verifica la transcripción: terminó sin error y cubre toda la duración.
4. Solo entonces se descarta el archivo. Si la transcripción falla, el audio se conserva y la tarea se reintenta.

El elemento queda de tipo audio; su versión apunta a la transcripción y guarda la huella, la duración y el formato del audio, y el procesador que transcribió. En autoridad (sección 8), la transcripción vale como nota o mensaje del usuario (nivel 3), porque eso es lo que el audio era.

Las imágenes son distintas: su descripción es una interpretación de lo que muestran, no su contenido exacto. Por eso la imagen original se conserva siempre (AC-04).

## 13. Decisiones del capítulo

El capítulo no tiene pendientes. Las decisiones de alcance están registradas en el documento maestro (AC-01 a AC-14); estas son las del modelo.

| Id | Decisión | Base |
| --- | --- | --- |
| DM-01 | Archivo, elemento y versión son conceptos separados; los bytes se identifican por huella y se guardan una vez. | 3.1.4, 6.3, AC-04 |
| DM-02 | Extracción e interpretación son conceptos distintos. | 4.1, 4.2 |
| DM-03 | La organización se representa con dimensiones, entidades y relaciones creadas desde un espacio vacío. | AC-01, AC-02 |
| DM-04 | Toda interpretación del sistema es una propuesta con autor, confianza y evidencia hasta que se confirma. | 5.5 |
| DM-05 | Los cambios se representan con versiones, relaciones de evolución y eventos inmutables; nada se sobrescribe. | 6.3, AC-05 |
| DM-06 | Las contradicciones se registran entre afirmaciones y nunca eliminan fuentes. | 7, CA-14 |
| DM-07 | Se manejan tres tiempos: acontecimiento (con precisión y origen), registro y validez. | 6.4 |
| DM-08 | Todo concepto pertenece a un espacio desde el piloto. | 10.5 |
| DM-09 | Intervención en dos formas: pregunta y aviso dentro de la confirmación. | AC-09 |
| DM-10 | Contradicciones detectadas solo donde hay solapamiento de entidades o acontecimientos. | AC-10 |
| DM-11 | Autoridad: confirmación del usuario, originales, notas y mensajes, interpretaciones del sistema. | AC-11 |
| DM-12 | Toda recepción tiene una intención; solo "incorporar" crea elementos. | Sección 12 |
| DM-13 | Del audio, el original es su transcripción exacta y verificada; el archivo se descarta después de verificarla. | AC-12 |
| DM-14 | El video no se incorpora. | AC-13 |
| DM-15 | Las recepciones se agrupan en contextos de conversación que se cierran por inactividad o por cambio de tema. | AC-14 |
