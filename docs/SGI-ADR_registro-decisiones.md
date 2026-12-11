# SGI-ADR · Registro de decisiones de arquitectura

Estado: aprobado (06-dic-2026). Deriva de SGI-SDD-001.

## Formato y criterio

Un ADR registra una decisión de arquitectura con alternativas reales cuyo cambio costaría rediseño. Umbrales, metas y comportamientos pasan a requisitos.

Plantilla: contexto · decisión · alternativas descartadas · consecuencias · origen. Estados: propuesto, aceptado, reemplazado. Un ADR aceptado no se edita: si cambia, se escribe otro que lo reemplaza.

| ADR | Decisión | Estado |
| --- | --- | --- |
| ADR-001 | Archivo, elemento y versión separados; originales por huella | Aceptado |
| ADR-002 | Evolución por versiones y eventos inmutables | Aceptado |
| ADR-003 | Clasificación emergente con dimensiones y entidades | Aceptado |
| ADR-004 | Una sola base PostgreSQL para datos, búsqueda y colas | Aceptado |
| ADR-005 | Búsqueda híbrida fusionada por posición | Aceptado |
| ADR-006 | Originales en grupo de cuentas gratuitas con doble copia | Aceptado |
| ADR-007 | Cifrado de sobre del lado del cliente | Aceptado |
| ADR-008 | Tres opciones de alojamiento con una sola imagen | Aceptado |
| ADR-009 | Python asíncrono en un solo proceso con puertos y adaptadores | Aceptado |
| ADR-010 | Telegram tras un adaptador, con servidor propio de Bot API | Aceptado |
| ADR-011 | Enrutador de IA multiproveedor con nivel gratuito primero | Aceptado |
| ADR-012 | Informes por dos caminos con servidor MCP de solo lectura | Aceptado |
| ADR-013 | Generación de documentos sin suite ofimática | Aceptado |
| ADR-014 | El espacio como frontera de seguridad con doble barrera | Aceptado |
| ADR-015 | La IA no ejecuta acciones | Aceptado |
| ADR-016 | Calidad con SonarQube alineado a ISO/IEC 25010 | Aceptado |
| ADR-017 | SQL a mano con psycopg y aislamiento por rol sin privilegios | Aceptado |
| ADR-018 | Primero Render + Neon, Oracle si hace falta | Aceptado |
| ADR-019 | Archivos repetidos: se reconocen solo dentro de un espacio | Aceptado |
| ADR-020 | Un único módulo de sistema consulta entre espacios | Aceptado |
| ADR-021 | Respaldo opcional en un disco físico | Aceptado |
| ADR-022 | Una sola copia por defecto en el MVP | Aceptado |

## Modelo y datos

### ADR-001 · Archivo, elemento y versión separados; originales por huella
- **Contexto:** el mismo archivo puede llegar varias veces, a varios espacios o como nueva versión; los originales no se borran (AC-04).
- **Decisión:** archivo (bytes por SHA-256, guardados una vez), elemento (identidad estable) y versión (estado que apunta a archivo o texto).
- **Descartadas:** un registro por archivo subido; identificar por nombre de archivo.
- **Consecuencias:** deduplicación exacta; ubicación física cambiable sin cambiar identidad; tabla de ubicaciones que mantener.
- **Origen:** DM-01, RF-01, RF-10.

### ADR-002 · Evolución por versiones y eventos inmutables
- **Contexto:** la información cambia en el mundo y también se registra mal; hay que responder qué sabía el sistema y qué estaba vigente en una fecha.
- **Decisión:** nada se sobrescribe. Modificación = versión nueva; corrección = evento con valor anterior; sustitución, ampliación y contradicción = relaciones. Tres tiempos. Eventos de solo inserción.
- **Descartadas:** actualizar en el lugar con historial aparte; bitácora sin semántica de vigencia.
- **Consecuencias:** consultas en el tiempo y trazabilidad completas; más tablas y consultas más elaboradas.
- **Origen:** DM-05, DM-07, AC-05, RF-07.

### ADR-003 · Clasificación emergente con dimensiones y entidades
- **Contexto:** espacios vacíos y sistema genérico (AC-01, AC-02).
- **Decisión:** dimensiones y entidades descubiertas, unidas por relaciones tipadas de lista cerrada; lo propuesto por el sistema tiene confianza hasta confirmarse.
- **Descartadas:** carpetas o categorías predefinidas; etiquetas libres; taxonomía fija por dominio.
- **Consecuencias:** sirve para cualquier dominio; exige control de duplicados y fragmentación y la política de preguntas y avisos.
- **Origen:** DM-03, DM-04, DC-03, DC-04.

### ADR-004 · Una sola base PostgreSQL para datos, búsqueda y colas
- **Contexto:** datos relacionales, atributos variables, búsqueda textual y semántica, colas persistentes, poca memoria, gratis en tres alojamientos.
- **Decisión:** PostgreSQL con JSON indexado, texto en español, pgvector y tablas de tareas con bloqueo de filas; Neon en la nube distribuida.
- **Descartadas:** Elasticsearch u OpenSearch; base vectorial aparte; SQLite; Spark SQL; servicio de colas aparte.
- **Consecuencias:** un solo sistema que respaldar; la base es la pieza crítica; en Neon vigilar 1 GB y 100 horas de cómputo al mes.
- **Origen:** DT-02, DT-04.

### ADR-005 · Búsqueda híbrida fusionada por posición
- **Contexto:** nombres, códigos y fechas exactos y también significados; metas obligatorias.
- **Decisión:** filtro exacto en SQL; búsqueda textual y vectorial sobre fragmentos fusionadas por RRF (constante 60, 50 mejores de cada una); expansión por relaciones.
- **Descartadas:** solo vectores; solo texto; fusión por puntajes calibrados.
- **Consecuencias:** robusto sin calibración; el índice semántico se retira si no mejora el conjunto de prueba.
- **Origen:** DR-02, DR-03, SD-05.

## Almacenamiento y alojamiento

### ADR-006 · Originales en un grupo de cuentas gratuitas con doble copia
- **Contexto:** originales que no se pueden perder, costo cero, preferencia por la nube.
- **Decisión:** 3 o 4 cuentas gratuitas dedicadas (MEGA, Google Drive, Box; OneDrive como cuarta) como una ubicación lógica; cada original en dos proveedores distintos; objetos por huella.
- **Descartadas:** PC como almacén principal; NAS o disco externo; almacenamiento de objetos de pago desde el inicio (queda como D3-O); una sola cuenta.
- **Consecuencias:** costo cero y tolerancia a la caída de una cuenta; unos 22 GB útiles; dependencia de proveedores gratuitos; riesgo aceptado de perder dos cuentas a la vez.
- **Origen:** AC-16, DA-02, DA-05, DT-05.

### ADR-007 · Cifrado de sobre del lado del cliente
- **Contexto:** originales en cuentas de terceros que pueden comprometerse.
- **Decisión:** clave por archivo (AES-256-GCM) cifrada con la clave maestra y guardada en la base; clave maestra con copia en gestor de contraseñas y papel.
- **Descartadas:** cifrado del proveedor; cifrado de rclone; una sola clave sin sobre.
- **Consecuencias:** un proveedor comprometido solo ve bytes cifrados; perder la clave maestra y sus copias es irrecuperable, por eso se ensaya cada trimestre.
- **Origen:** DA-03, DS-04, DS-05, SD-03.

### ADR-008 · Tres opciones de alojamiento con una sola imagen
- **Contexto:** costo cero; Oracle pide tarjeta; la nube sin tarjeta tiene pocos recursos; el PC depende del hogar.
- **Decisión:** el mismo núcleo en contenedor en Oracle Always Free (principal), Render + Neon (sin tarjeta) o el PC; servidor de pago como último recurso; configuración por variables.
- **Descartadas:** Google Cloud e2-micro; Koyeb; Render sin base externa; Supabase como base.
- **Consecuencias:** núcleo en 512 MB sin disco propio; en Render sin servidor propio de Bot API (20 MB); pruebas en el perfil más pobre.
- **Origen:** DO-02, C10 sección 1.

## Núcleo, canal, IA y generación

### ADR-009 · Python asíncrono en un solo proceso con puertos y adaptadores
- **Contexto:** trabajo de espera de red; mejor ecosistema de documentos e IA; mantenimiento por una persona.
- **Decisión:** Python asíncrono, un proceso; dominio sin dependencias; adaptadores tras puertos.
- **Descartadas:** TypeScript; Go; Rust como lenguaje principal; microservicios.
- **Consecuencias:** cabe en 512 MB; tecnologías reemplazables; un punto lento puede reescribirse (Rust con PyO3) o separarse.
- **Origen:** DT-01, SD-09.

### ADR-010 · Telegram tras un adaptador, con servidor propio de Bot API
- **Contexto:** uso desde el celular sin interfaz propia; archivos de más de 20 MB.
- **Decisión:** adaptador de mensajes normalizados; webhook con token secreto; servidor oficial de Bot API en Oracle y PC; Bot API pública en Render; ingreso por invitación.
- **Descartadas:** WhatsApp; interfaz web propia; consulta periódica.
- **Consecuencias:** sin límite de descarga con servidor propio; retención de 24 horas que fija la meta de recuperación; otro canal = otro adaptador.
- **Origen:** DK-01 a DK-05, DT-03, SD-07.

### ADR-011 · Enrutador de IA multiproveedor con nivel gratuito primero
- **Contexto:** tope de USD 5; cupos gratuitos cambiantes; sensible fuera de niveles con revisión; prohibido sumar cupos con varias cuentas.
- **Decisión:** enrutador por tarea, cupo, tope y sensibilidad: Gemini Flash-Lite gratuito; DeepSeek o Qwen de respaldo; proveedor de pago con términos adecuados para lo sensible; modelo del usuario para informes; modelos en configuración y límites leídos en vivo.
- **Descartadas:** un solo proveedor; varias cuentas del mismo proveedor; modelos locales para todo.
- **Consecuencias:** costo controlado y tolerancia a recortes; más integración y pruebas por proveedor; calidad medida con el corpus.
- **Origen:** AC-20, DS-10, DT-06.

### ADR-012 · Informes por dos caminos con servidor MCP de solo lectura
- **Contexto:** Claude ya hace buenos informes con datos y una skill.
- **Decisión:** camino A, Claude externo por MCP de solo lectura por espacio; camino B, el núcleo replica el flujo con las mismas skills.
- **Descartadas:** acceso directo a la base; solo generador interno.
- **Consecuencias:** informes grandes sin gastar el tope; MCP por HTTPS; skills versionadas; citas en ambos caminos.
- **Origen:** C10 sección 7, SD-10.

### ADR-013 · Generación de documentos sin suite ofimática
- **Contexto:** Word, PDF, Excel y ZIP en 512 MB.
- **Decisión:** python-docx, openpyxl, WeasyPrint, zipfile; presentaciones en PDF.
- **Descartadas:** LibreOffice en el servidor; PowerPoint.
- **Consecuencias:** ligero y portable; plantillas de PDF en HTML y de Word con marcadores.
- **Origen:** DG-01, DT-07.

## Seguridad y calidad

### ADR-014 · El espacio como frontera de seguridad con doble barrera
- **Contexto:** crecimiento a varios usuarios y espacios.
- **Decisión:** todo registro con espacio; repositorio que lo exige y seguridad por filas de PostgreSQL; contexto de IA y MCP sin mezclar espacios.
- **Descartadas:** una base por espacio; solo filtro en el código.
- **Consecuencias:** aislamiento verificable con pruebas de dos espacios; variable de sesión del espacio obligatoria.
- **Origen:** DS-01, RF-06, SD-01.

### ADR-015 · La IA no ejecuta acciones
- **Contexto:** contenido con posibles instrucciones ocultas.
- **Decisión:** contenido delimitado; salidas en formato fijo validado; acciones solo del núcleo; MCP sin escritura.
- **Descartadas:** agentes con herramientas de escritura.
- **Consecuencias:** inmune a instrucciones ocultas en lo que importa; menos flexibilidad, innecesaria.
- **Origen:** DS-07, SD-06.

### ADR-016 · Calidad con SonarQube alineado a ISO/IEC 25010
- **Contexto:** métricas obligatorias y normas ISO.
- **Decisión:** SonarQube como compuerta para fiabilidad, seguridad y mantenibilidad; demás características por pruebas; evaluación según ISO/IEC 25023 y 25040; piloto de 4 semanas.
- **Descartadas:** solo pruebas sin análisis estático; metas aspiracionales.
- **Consecuencias:** ningún cambio entra sin cumplir metas; falta decidir dónde corre SonarQube.
- **Origen:** AC-17, AC-18, PA-05.

## Implementación

### ADR-017 · SQL a mano con psycopg y aislamiento por rol sin privilegios
- **Contexto:** 512 MB; seguridad por filas y búsqueda híbrida piden control del SQL; en Neon el usuario dueño se salta la seguridad por filas.
- **Decisión:** psycopg con consultas parametrizadas y Alembic solo para migrar. Cada unidad de trabajo adopta el rol `rag_app` y fija el espacio en la transacción.
- **Descartadas:** ORM de SQLAlchemy; asyncpg con migrador propio; solo filtro en el código.
- **Consecuencias:** una sola cadena de conexión; el aislamiento depende de pasar siempre por la unidad de trabajo, y una inyección de SQL podría abandonar el rol, por eso nunca se arma SQL con datos.
- **Origen:** ADR-004, ADR-014, diseño de I0.

### ADR-018 · Primero Render + Neon, Oracle si hace falta
- **Contexto:** Render y Neon no piden tarjeta y permiten empezar ya; Oracle depende de que el registro la acepte (P-01).
- **Decisión:** se despliega primero en Render + Neon y se pasa a Oracle si no alcanza. Reemplaza el orden de ADR-008; la imagen única y las tres opciones se mantienen.
- **Descartadas:** esperar a Oracle para empezar; el PC como primera opción.
- **Consecuencias:** en Render no hay servidor propio de Bot API (descargas de hasta 20 MB); hay que vigilar 1 GB y 100 horas de cómputo de Neon.
- **Origen:** AC-22, DO-02.

### ADR-019 · Archivos repetidos: se reconocen solo dentro de un espacio
- **Contexto:** C01 (caso 14) pedía guardar una sola vez un archivo presente en dos espacios; ADR-014 exige que todo registro lleve espacio.
- **Decisión:** la huella es única dentro de cada espacio. Cada espacio tiene su clave y su objeto.
- **Descartadas:** una tabla global de archivos sin seguridad por filas.
- **Consecuencias:** un archivo en dos espacios ocupa el doble; ningún espacio puede deducir qué tiene otro. RQF-03 se cumple por espacio.
- **Origen:** AC-23, ADR-014, diseño del almacén.

### ADR-020 · Un único módulo de sistema consulta entre espacios
- **Contexto:** al llegar un mensaje, un código de invitación o el turno de una tarea, todavía no se sabe de qué espacio es; la seguridad por filas lo impediría ver.
- **Decisión:** `adaptadores/postgres/sistema.py` usa la conexión dueña solo para averiguar el espacio (de una persona, de una invitación, de la siguiente tarea) y para tablas del sistema sin espacio (`usuario`, `intento`, `uso_de_cuenta`, `credencial`). Todo lo demás pasa por `en_espacio`.
- **Descartadas:** funciones con privilegios en la base; quitar la seguridad por filas a esas tablas.
- **Consecuencias:** ese módulo es código sensible: cada consulta nueva allí se revisa como cambio de seguridad.
- **Origen:** ADR-014, ADR-017, diseño de la recepción.

### ADR-021 · Respaldo opcional en un disco físico
- **Contexto:** el riesgo mayor es perder una cuenta entera o la base; las dos copias en la nube no cubren un error propio ni la pérdida de varias cuentas.
- **Decisión:** un comando manual baja los originales cifrados y exporta la base, cifrada con la clave maestra, a un disco. Restaura sobre una base vacía sin necesitar las nubes. Es opcional: nada depende de él.
- **Descartadas:** copia automática (el disco no está siempre conectado); `pg_dump` (otra herramienta, con versión atada al servidor).
- **Consecuencias:** quien lo usa guarda la clave maestra aparte; una tabla nueva se agrega a la lista del respaldo (una prueba lo exige). Lee entre espacios por `sistema.py` (ADR-020), solo al ejecutarlo la persona dueña.
- **Origen:** C02, pedido del 08-dic-2026.

### ADR-022 · Una sola copia por defecto en el MVP
- **Contexto:** hay una cuenta gratuita por proveedor; con dos copias el espacio útil baja de 45 GB a unos 22 GB.
- **Decisión:** cada original se guarda una vez, verificado, en la cuenta con más espacio libre; `RAG_COPIAS=2` devuelve la doble copia. Reemplaza la doble copia obligatoria de ADR-006 y de RQF-02 mientras dure el MVP.
- **Descartadas:** mantener dos copias; pagar almacenamiento (D3-O, más adelante).
- **Consecuencias:** si se pierde o cierran una cuenta, se pierden sus archivos salvo que estén en el respaldo en disco (ADR-021). Subir a 2 después no duplica solo lo ya guardado. Desde la interfaz del bot, la administración elige 1 o 2 en cada espacio; `RAG_COPIAS` queda como valor inicial.
- **Origen:** decisión del dueño del 11-dic-2026.

