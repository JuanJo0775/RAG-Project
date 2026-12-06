# SGI-BASE-001 · Capítulo 3: Recuperación

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 3 — Recuperación |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 8, 21.3 |

## 1. Propósito y alcance

Este capítulo define cómo el sistema encuentra con precisión lo que el usuario pide (un documento completo, un fragmento, una imagen, una versión concreta o un conjunto de evidencias) y cómo entrega el original.

- **Entradas:** C01 (fragmentos como unidad de búsqueda, dimensiones, entidades, relaciones, tres tiempos, vigencia) y C02 (referencias internas a los archivos, entrega por el canal o con enlace temporal).
- **Principio rector:** se busca en fragmentos, metadatos y relaciones; se entrega el original. Nunca se envía todo lo almacenado a un modelo (8.6).
- **Sin tecnologías (AC-07):** los mecanismos se describen por capacidad; los motores e índices se eligen en C10.
- **Fuera de alcance:** redacción de informes (C06) e interfaz de entrega (C07), salvo lo que condiciona la recuperación.

## 2. Qué puede pedir el usuario

| Tipo | Ejemplo | Qué recibe el usuario | Sección del maestro |
| --- | --- | --- | --- |
| R1. Archivo concreto | "Mándame el taller de comprensión lectora" | El original | 8.3 |
| R2. Archivos por criterios | "Las fotos de castellano de la segunda semana de julio" | Los originales que cumplen, agrupados | 8.4 |
| R3. Conjunto relacionado | "Todo lo de la actividad del 12 de julio" | Los originales y una lista de qué es cada uno | 8.5 |
| R4. Dato o respuesta | "¿Cuándo es la evaluación de la unidad 2?" | La respuesta con su fuente citada y su vigencia | 8.2 |
| R5. Historial | "¿Qué se había planeado en julio para la unidad 2?" o "¿qué cambió?" | Versiones o afirmaciones de esa fecha y las diferencias | 6.5 |
| R6. Insumo para un resultado | "Hazme el informe de julio con evidencias" | Lo que C06 necesita: fragmentos y originales seleccionados | 8.6, 9.3 |

Una solicitud puede combinar tipos: "el informe de julio y también las fotos que usaste" es R6 seguido de R3 sobre las fuentes del resultado (Escenario E del maestro).

## 3. Flujo de una consulta

```text
Solicitud ──> Interpretar ──> ¿Ambigua? ──no──> Filtrar (fechas y entidades)
   ^          (consulta          │                      │
   │          estructurada)      │ sí                     v
   └──── pregunta al usuario ────┘                 Ordenar (textual + semántica)
                                                         │
Entregar <── Verificar <── Expandir por relaciones <─────┘
(originales  (agrupar y
 o cita)      vigencia)
```

Solo interpretar, y a veces verificar, usan IA; filtrar, expandir y entregar son exactos. Si el filtrado no encuentra nada, se relajan los filtros de uno en uno y se informa cuál se relajó.

## 4. Interpretación de la solicitud

Antes de buscar, la solicitud en lenguaje natural se convierte en una **consulta estructurada**.

| Campo | Qué contiene | Ejemplo para "fotos de castellano de la segunda semana de julio" |
| --- | --- | --- |
| Tipo | R1 a R6 | R2 |
| Espacio | Siempre el del usuario (RF-06) | Docencia 2026 |
| Tipo de elemento | Imagen, documento, tabla, texto, audio | Imagen |
| Entidades | Valores de dimensiones y otras entidades, resueltos contra nombres y alias existentes | Asignatura = castellano |
| Rango temporal | Fechas concretas, ya resueltas | 2026-07-06 a 2026-07-12 |
| Qué tiempo | Acontecimiento (por defecto), registro ("lo que subí") o validez ("lo vigente en") | Acontecimiento |
| Vigencia | Solo vigente (por defecto), incluir histórico o solo histórico | Solo vigente |
| Texto de búsqueda | Lo que no encajó en un filtro | (vacío) |
| Entrega | Originales, respuesta citada, lista o insumo para C06 | Originales |

### Cómo se resuelve

- **Nombres:** la IA recibe solo la lista compacta de dimensiones, entidades y alias del espacio, no el contenido.
- **Fechas relativas:** se convierten en fechas exactas usando la fecha actual; los periodos registrados como entidades aportan sus fechas.
- **Validación:** la consulta debe cumplir su estructura y referirse solo a entidades existentes; nunca se busca con una entidad inventada.
- **Costo:** basta un modelo pequeño; entrada corta y salida estructurada.

### Cuándo preguntar antes de buscar

| Situación | Comportamiento |
| --- | --- |
| Un nombre corresponde a varias entidades | Pregunta con las opciones encontradas, cada una con su fecha |
| Más de 30 resultados | Entrega un resumen agrupado por entidad o fecha y pregunta cuáles enviar |
| Ningún resultado | Relaja filtros de uno en uno (primero el rango temporal, luego las entidades inferidas) e informa qué relajó |
| Fecha ambigua (mes sin año, con datos de varios años) | Usa el más reciente y lo dice; pregunta solo si hay resultados en ambos |

## 5. Mecanismos de búsqueda

Orden fijo: primero se filtra con lo exacto (espacio, tipo, fechas, entidades, vigencia), después se ordena con texto y significado dentro de lo filtrado y al final se expande por relaciones.

| Mecanismo | Para qué sirve | Sobre qué opera | IA al consultar |
| --- | --- | --- | --- |
| Exacta | Identificador, huella, nombre original | Datos estructurados | No |
| Estructurada | Tipo de elemento, entidades, dimensiones, estado, vigencia | Datos estructurados | No |
| Temporal | Rangos en cualquiera de los tres tiempos, respetando la precisión | Datos estructurados | No |
| Relacional | Lo vinculado a algo, en varios saltos (RF-09) | Relaciones | No |
| Textual | Palabras exactas, nombres propios, códigos, números; tolerante a tildes y formas de la palabra en español | Índice de texto completo de los fragmentos | No |
| Semántica | Significado aunque cambien las palabras | Índice vectorial de los fragmentos | Solo para vectorizar la consulta |
| Híbrida | Combinación de las anteriores | Todo | Depende |

- **Fechas con precisión:** un elemento con fecha "julio de 2026" aparece en una búsqueda de "la segunda semana de julio" como coincidencia posible, por debajo de los de fecha exacta. Sin fecha de acontecimiento, se usa la de registro y se indica.
- **Fusión textual y semántica:** cada una produce su orden; se fusionan por posiciones (por ejemplo, fusión por rango recíproco), sin calibrar puntajes. La textual protege nombres propios, códigos y números.

| Tipo | Filtrado | Ordenamiento | Expansión relacional |
| --- | --- | --- | --- |
| R1 | Exacta o estructurada | Textual y semántica sobre título y descripción | No |
| R2 | Estructurada y temporal | Por fecha; textual y semántica si hay texto | No |
| R3 | Estructurada para encontrar la entidad | — | Sí, hacia todo lo vinculado |
| R4 | Estructurada y temporal | Híbrida sobre fragmentos y afirmaciones | Hacia afirmaciones que sustituyen o contradicen |
| R5 | Estructurada, temporal por registro o validez, con histórico | Por fecha | Por versiones y relaciones de evolución |
| R6 | Estructurada y temporal según el encargo | Híbrida | Hacia evidencias de cada actividad |

**Índice semántico:** se incluye desde el piloto. Si en el conjunto de prueba no mejora los resultados frente a la búsqueda textual, se retira sin afectar nada más (RF-04).

## 6. Qué se indexa

| Contenido | Unidad de fragmento | Qué texto se indexa | Localizador |
| --- | --- | --- | --- |
| Imagen | La imagen entera | Descripción de la IA + OCR + texto del usuario que la acompañó | La imagen; región si el OCR la da |
| PDF o documento de texto | Sección o párrafos agrupados sin cruzar títulos; si no hay estructura, bloques de tamaño fijo con solapamiento | Texto extraído | Página y sección |
| Documento escaneado | Página | OCR | Página |
| Hoja de cálculo | Cada hoja con su encabezado; tablas grandes por grupos de filas que repiten el encabezado | Encabezados, nombres de hoja y filas; la tabla original se conserva aparte | Hoja y rango de celdas |
| Presentación | Diapositiva | Texto, notas y descripción de imágenes | Número de diapositiva |
| Transcripción de audio | Segmentos de un mismo tema | Texto transcrito | Minuto inicial y final |
| Texto sin archivo | El mensaje; si es largo, por párrafos | El texto | El mensaje |
| Afirmación | Cada afirmación | Su enunciado | Fragmento que la respalda |

Cada fragmento lleva sus datos de filtrado (espacio, elemento, versión, tipo, entidades, tres tiempos, vigencia), un encabezado de contexto (título, entidades principales y fecha del elemento, antepuestos antes de indexar) y su localizador.

El índice se actualiza al terminar el procesamiento de una versión, al cambiar relaciones o entidades de un elemento, al depurar (los fragmentos del archivo borrado salen del índice) y se reconstruye completo cuando cambia el método de indexación.

## 7. Verificación, vigencia y entrega

### De fragmentos a elementos

1. Agrupar los fragmentos por elemento.
2. Quitar duplicados marcados como *posible duplicado de*.
3. Verificar la correspondencia: en R1, R2, R3 y R5 los filtros son exactos; en R4 y R6 un modelo pequeño revisa solo los primeros candidatos (por ejemplo, 10). Para criterios visuales se compara con la descripción guardada y, si no basta, con la imagen original, solo para los candidatos.

### Vigencia por defecto

- Coincidencia en versión histórica: se entrega la vigente y se avisa.
- Historial (R5): versiones con fechas y diferencias.
- Contradicción abierta: ambas afirmaciones con sus fuentes, marcadas sin resolver.
- Elemento depurado (AC-15): se informa qué era y cuándo se depuró.

### Entrega

| Cantidad | Forma de entrega |
| --- | --- |
| 1 a 5 archivos | Cada original por el canal, con una línea que dice qué es y de qué fecha |
| Más de 5, o archivos grandes para el canal | Un paquete comprimido o un enlace temporal, más una lista de su contenido |
| Conjunto relacionado (R3) | Paquete organizado por tipo de relación, con índice de identificadores y descripciones |

Los umbrales son configurables y se ajustan en C07 según los límites del canal. Toda entrega dice con qué criterios se buscó.

## 8. Selección de contexto para la IA

| Nivel | Qué se le da al modelo | Cuándo basta |
| --- | --- | --- |
| 1. Fichas | Título, tipo, fecha, entidades y descripción breve de cada candidato | Elegir evidencias, ordenar actividades, responder qué se hizo y cuándo |
| 2. Fragmentos | Los mejor ordenados, con identificador y localizador | Responder un dato, citar, redactar con respaldo |
| 3. Documento completo | El texto entero o la imagen original de un elemento | Solo si el modelo lo pide expresamente, y solo para ese elemento |

- **Presupuesto por solicitud** configurable; si se alcanza, se informa qué quedó fuera.
- **Citas obligatorias por identificador:** una afirmación sin id de respaldo no pasa a un resultado (C06).
- **Vigencia explícita:** lo vigente primero; lo histórico o contradicho, etiquetado.
- **Restricción de procesamiento:** los elementos "solo procesadores locales" no van a modelos externos; si no hay modelo local, se avisa.
- **Periodos grandes:** primero agregación estructurada, luego selección de evidencias por actividad, al final redacción.

## 9. Calidad de la recuperación

### Conjunto de prueba

Al menos 50 solicitudes reales repartidas entre R1 y R6, con errores de tipeo y fechas relativas, cada una con su respuesta correcta marcada a mano. Se construye durante el piloto, se amplía con cada fallo real y se ejecuta completo antes y después de cambiar cualquier mecanismo.

### Métricas

| Métrica | Qué mide | Meta obligatoria del piloto |
| --- | --- | --- |
| Acierto del primero (R1) | El archivo pedido es el primero entregado | ≥ 90 % |
| Exhaustividad (R2, R3) | De los correctos, cuántos se entregaron | ≥ 95 % |
| Precisión (R2, R3) | De los entregados, cuántos eran correctos | ≥ 90 % |
| Fuente correcta (R4) | La respuesta cita el fragmento que la respalda | ≥ 90 % |
| Respuestas sin fuente | Datos entregados sin respaldo citado | 0 |
| Interpretación correcta | Fechas, entidades y tipo bien resueltos | ≥ 95 % |
| Costo por consulta | Gasto de IA de una consulta típica | Se mide en el piloto; límite en C09 |
| Tiempo de respuesta | De la solicitud a la entrega | Se mide en el piloto; límite en C09 |

**Carácter obligatorio (AC-17, AC-18):** son criterios de aceptación. El piloto debe ser completamente funcional y no se acepta si alguna meta no se cumple. En ISO/IEC 25010 corresponden a la adecuación funcional y a la eficiencia de desempeño; la calidad del código se controla aparte con un umbral de calidad en un analizador como SonarQube. Ambos se detallan en C11.

## 10. Casos límite y decisiones

| Caso | Tratamiento |
| --- | --- |
| "La última foto que te mandé" | Se busca por tiempo de registro |
| Nombre mal escrito | La resolución de nombres tolera errores y alias; la textual tolera tildes |
| Elemento recibido pero sin procesar | Aparece por sus datos de recepción y se indica que su contenido aún no está analizado |
| Mensaje que incorpora y consulta a la vez | Se separan las intenciones: primero se conserva, luego se busca |
| Solicitud sobre otro espacio | Imposible por diseño (RF-06) |
| Lo pedido está en un elemento depurado | Se informa qué era y cuándo se depuró |
| Lo pedido está solo dentro de una imagen y no fue capturado por OCR ni descripción | No se encuentra por texto; se registra como fallo para el conjunto de prueba |
| Datos con restricción de procesamiento | Se buscan y entregan; solo la redacción con IA externa queda limitada |

| Id | Decisión | Base |
| --- | --- | --- |
| DR-01 | Toda solicitud se convierte primero en una consulta estructurada validada contra las entidades existentes. | Sección 4 |
| DR-02 | Orden fijo: filtrar con lo exacto, ordenar con textual y semántica fusionadas por posiciones, expandir por relaciones. | Sección 5 |
| DR-03 | Índice semántico desde el piloto, sujeto a que mejore el conjunto de prueba. | Sección 5 |
| DR-04 | La unidad indexada es el fragmento, con datos de filtrado, encabezado de contexto y localizador. | Sección 6 |
| DR-05 | Se entrega lo vigente por defecto; lo histórico, contradicho y depurado se informa. | Sección 7 |
| DR-06 | Contexto para IA por niveles, con presupuesto por solicitud y citas obligatorias. | Sección 8 |
| DR-07 | Máximo 5 archivos sueltos por respuesta; resumen y pregunta con más de 30 resultados. | Acordado 04-dic-2026 |
| DR-08 | Las metas de la sección 9 son criterios de aceptación obligatorios del piloto. | AC-17, AC-18 |
