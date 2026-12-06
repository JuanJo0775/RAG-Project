# SGI-BASE-001 · Capítulo 10: Selección tecnológica

Estado: cerrado (06-dic-2026). Capítulo detallado del documento maestro SGI-BASE-001.

## 1. Criterios de selección

Este capítulo elige tecnologías por responsabilidad, contra lo que fijaron C01 a C09. Ninguna se elige por preferencia: cada una debe pasar estos filtros, en este orden.

| N.º | Criterio | De dónde sale | Cómo se aplica |
| --- | --- | --- | --- |
| 1 | Cumple los requisitos del capítulo que la exige | C01–C09 | Filtro eliminatorio |
| 2 | Corre igual en las tres opciones de alojamiento: Oracle (Arm), nube distribuida (Render + Neon, poca memoria y sin disco propio) y el PC | C09, sección 3 | Eliminatorio: nada que funcione en una sola |
| 3 | Costo cero en el piloto o dentro del tope de IA de USD 5 al mes; sin tarjeta cuando exista alternativa | AC-16, C09 | Eliminatorio |
| 4 | Memoria: el núcleo debe caber en 512 MB para no descartar la nube distribuida | C09 | Preferente |
| 5 | Madurez: mantenido activamente, documentación y comunidad | AC-17 | Preferente |
| 6 | Medible con ISO/IEC 25010 y SonarQube (análisis estático, cobertura de pruebas) | AC-17, AC-18 | Eliminatorio para el lenguaje |
| 7 | Reemplazable: cada tecnología queda detrás de una interfaz propia, para cambiarla sin rediseñar | AC-07 | Obligatorio en el diseño |
| 8 | Mantenimiento mínimo para una sola persona | AC-19, C09 | Preferente |

Cada elección queda registrada como decisión DT-xx con su alternativa descartada y el motivo, para convertirse después en un ADR.

## 2. Lenguaje y núcleo

| Alternativa | A favor | En contra | Veredicto |
| --- | --- | --- | --- |
| **Python** | Las bibliotecas de IA, OCR, PDF, Word y Excel son las más completas; clientes oficiales de Gemini, Claude y de los proveedores chinos compatibles con OpenAI; SonarQube lo analiza | Más memoria y menos velocidad que Go; tipado opcional | **Elegido** |
| TypeScript (Node) | Buen tipado, buen soporte de Telegram | Generar Word y Excel y leer PDF es más pobre; dos ecosistemas si el OCR exige Python | Descartado |
| Go | Muy poca memoria, un solo binario | Pocas bibliotecas de documentos e IA; más código propio | Descartado |

**Forma del núcleo:** un solo proceso asíncrono que contiene el adaptador del canal, el orquestador de tareas y los trabajadores. Cabe en 512 MB si el OCR pesado y la IA corren fuera (AC-20). Se separa en procesos solo si la medición lo pide.

- **Servidor web mínimo** para recibir notificaciones del canal y el aviso de vida (C09): un marco ligero asíncrono de Python.
- **Colas y tareas (C04):** en la misma base de datos, con una tabla de tareas y bloqueo de filas al tomarlas, sin un servicio de colas aparte. Ahorra memoria, sobrevive a reinicios y las claves de idempotencia viven junto a los datos. Se cambia a un servicio de colas solo si el volumen lo exige.
- **Tipado y calidad:** anotaciones de tipo verificadas en cada cambio, formateador y analizador automáticos, y SonarQube con las metas de AC-17 (C11).

## 3. Canal

- **Biblioteca de Telegram:** python-telegram-bot (asíncrona, madura, permite servidor propio de Bot API y webhook). aiogram queda como alternativa.
- **Servidor propio de Bot API (C07):** el servidor oficial de código abierto de Telegram, en su propio contenedor. Se usa en Oracle y en el PC.
- **En la nube distribuida (Render + Neon):** no hay sitio para ese servidor; se usa la Bot API pública con su límite de 20 MB por descarga. El núcleo no cambia: solo la dirección del servidor en la configuración.
- **Modo de recepción:** notificación (webhook) en las tres opciones. En Render es obligatorio, porque cada mensaje entrante es lo que lo despierta.

## 4. Base de datos y búsqueda

**Elección: PostgreSQL** en las tres opciones. En Oracle y el PC corre en su contenedor; en la nube distribuida es Neon (PostgreSQL administrado). El mismo esquema y las mismas consultas sirven en los tres casos.

| Necesidad | Cómo la cubre PostgreSQL |
| --- | --- |
| Elementos, versiones, relaciones tipadas, afirmaciones y eventos inmutables (C01) | Tablas relacionales con restricciones; eventos en una tabla de solo inserción |
| Atributos que emergen de cada espacio (AC-01, AC-02) | Columnas de documento JSON indexadas, sin cambiar el esquema |
| Búsqueda textual en español (C03) | Búsqueda de texto completo integrada, con diccionario español y sin acentos |
| Búsqueda semántica (C03) | Extensión pgvector, disponible también en Neon |
| Fusión por posición (RRF) y expansión relacional | Una consulta que combina ambas listas y sigue relaciones |
| Colas y tareas (C04) | Tabla de tareas con bloqueo de filas (sección 2) |

**Espacio:** para no pasar de 1 GB en Neon, los vectores se guardan en media precisión y con pocas dimensiones (256 a 768, según el modelo de la sección 6). Si un día no alcanza, se mueve a Oracle o al PC.

**Descartados:** un buscador aparte (Elasticsearch u OpenSearch), por la memoria que exige; una base vectorial aparte, porque pgvector basta; SQLite, porque no funciona en la nube distribuida, donde el disco se borra; Spark SQL (sugerido el 04-dic-2026), porque está hecho para clústeres y volúmenes de muchos gigas o teras, necesita varios GB de memoria solo para arrancar y no cabe en ninguna de las tres opciones.

## 5. Almacenamiento de originales

AC-16 pide 3 o 4 cuentas gratuitas dedicadas, no atadas a Google, con cada original en dos cuentas de proveedores distintos.

| Proveedor | Espacio gratuito | Observación |
| --- | --- | --- |
| MEGA | 20 GB | El de más espacio; limita la transferencia gratuita y puede borrar cuentas inactivas por mucho tiempo |
| Google Drive | 15 GB, compartidos con Gmail y Fotos | Interfaz de programación muy estable |
| Box | 10 GB | Interfaz sólida, orientada a empresas |
| OneDrive | 5 GB | Útil como cuarta cuenta |

Datos de espacio según TechRepublic y Gizmodo, consultados el 04-dic-2026.

**Propuesta:** MEGA + Google Drive + Box (45 GB brutos, unos 22 GB útiles con doble copia). OneDrive como cuarta si hace falta.

- **Acceso unificado:** se evalúa rclone, que soporta los cuatro; si un proveedor falla, se usa su cliente oficial detrás de la misma interfaz propia.
- **Cifrado del lado del cliente (C02):** cada archivo se cifra antes de subirlo, con la clave maestra de C08.
- **Actividad:** el sistema lee periódicamente de cada cuenta para que ninguna quede inactiva.

## 6. Inteligencia artificial

Todo proveedor queda detrás de una interfaz propia con tres operaciones: describir una imagen o documento, clasificar y extraer, y redactar. Un enrutador elige el proveedor según la tarea, el cupo disponible, el tope de USD 5 y si el contenido está marcado como sensible (AC-20).

| Tarea | Principal | Respaldo | Notas |
| --- | --- | --- | --- |
| Leer fotos y documentos, clasificar, extraer (C04) | Gemini Flash-Lite, nivel gratuito | DeepSeek con visión o Qwen, de pago muy barato | Límites por proyecto; ya fueron recortados antes, así que se leen en vivo |
| Lo mismo, contenido sensible | Proveedor de pago cuyos términos excluyan usar los datos | Ninguno gratuito | DS-10 |
| Transcribir audios | Gemini | Otro proveedor; faster-whisper local en Oracle (en el PC sería lento) | La transcripción verificada es el original (AC-12); APIs de pago como respaldo; pytranscript descartado |
| Vectores para búsqueda semántica | Modelo con dimensión reducible | El de otro proveedor | Se elige midiendo calidad en español en el piloto |
| Informes y respuestas largas | El que elija el usuario; previsto Claude | Otro de buen razonamiento | Cuenta contra el tope |

**Costo del respaldo:** DeepSeek cobra las imágenes como texto; fuera de hora pico salen unas 11 800 imágenes por dólar. Aunque Gemini se agote, organizar fotos cabe en el tope.

**Nombres de modelos:** van en la configuración, nunca en el código.

**OCR local:** solo para PDF escaneados de texto impreso, con un motor libre en el mismo contenedor.

## 7. Generación de documentos

| Formato | Tecnología | Motivo |
| --- | --- | --- |
| Word | python-docx con plantillas propias | Ligera, sin programas externos |
| Excel | openpyxl | Ligera; fórmulas y formato |
| PDF | De HTML a PDF con WeasyPrint | Plantillas en HTML; mucho menos memoria que una suite ofimática |
| ZIP | Biblioteca estándar de Python | Sin dependencias |

Se descarta LibreOffice en el servidor por memoria. Las presentaciones se entregan en PDF (C06).

### Informes: dos caminos (propuesta del usuario, 04-dic-2026)

| Camino | Cómo funciona | Cuándo |
| --- | --- | --- |
| A. Claude externo | El sistema expone un acceso de solo lectura por espacio mediante un servidor MCP propio (nunca la base directa), con búsqueda, lectura de elementos y enlaces temporales de 30 minutos. El usuario conecta Claude y usa la skill que quiera | Informes grandes o a medida; gasto en la suscripción del usuario |
| B. Interno, desde Telegram | El núcleo recupera (C03), carga la skill o plantilla de instrucciones del tipo de informe, llama al modelo de informes y arma el Word, PDF o Excel | Informes rutinarios; cuenta contra el tope |

- Las skills se guardan como archivos de instrucciones versionados; ambos caminos usan las mismas.
- Reglas que no cambian: citas obligatorias y verificación (C06), acceso limitado al espacio (C08), sin credenciales de escritura para la IA.
- ZIP, listados en Excel y documentos simples los genera siempre el sistema, sin IA.

## 8. Despliegue, vigilancia y copias

- **Contenedores:** Docker con archivo de composición para Oracle y el PC (núcleo, PostgreSQL y servidor de Bot API). En Render solo la imagen del núcleo y la base en Neon. La misma imagen para Arm y x86.
- **Vigilancia externa:** servicio gratuito de avisos de vida cada 5 minutos (C09); en Render también lo mantiene despierto.
- **Copias:** volcado cifrado diario de la base y de eventos cada hora al grupo de cuentas (C02, C09).
- **Calidad:** SonarQube e integración continua gratuita en cada cambio (C11).

## 9. Decisiones y pendientes

| Id | Decisión |
| --- | --- |
| DT-01 | Python asíncrono en un solo proceso |
| DT-02 | Colas y tareas en PostgreSQL, sin servicio de colas |
| DT-03 | python-telegram-bot por notificación; servidor propio de Bot API en Oracle y PC, Bot API pública en Render |
| DT-04 | PostgreSQL con búsqueda de texto en español y pgvector; Neon en la nube distribuida |
| DT-05 | MEGA + Google Drive + Box para originales, cifrados antes de subir; acceso unificado a evaluar con rclone |
| DT-06 | Enrutador de IA: Gemini Flash-Lite gratuito, respaldo DeepSeek o Qwen, informes con el modelo que elija el usuario |
| DT-07 | python-docx, openpyxl, WeasyPrint y ZIP estándar; informes por dos caminos con acceso MCP de solo lectura |
| DT-08 | Docker, aviso de vida externo, copias cifradas, SonarQube e integración continua |

### Pendientes (para la implementación)

- [ ] Probar rclone con MEGA, Drive y Box.
- [ ] Medir en el piloto el modelo de vectores y el tamaño real de la base contra 1 GB.
- [ ] Confirmar en vivo los límites gratuitos de Gemini al crear el proyecto.
- [ ] Elegir el proveedor de pago para contenido sensible.
