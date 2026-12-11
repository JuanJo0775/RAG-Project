# SGI-SDD-001 · Documento de diseño de software detallado

Estado: aprobado (06-dic-2026). Consolida SGI-BASE-001 y sus capítulos C01 a C11. Diagrama de arquitectura en la versión viva: https://claude.ai/artifact/Rbr69SSQE8CRNqj5WcydZj

## 1. Introducción

### 1.1 Propósito
Describe el diseño detallado del sistema genérico de gestión y aprovechamiento de información (SGI). Une lo decidido en SGI-BASE-001 y sus once capítulos. De aquí salen los ADR, los requisitos y la implementación.

### 1.2 Alcance
- Recibe por un canal de mensajería fotos, documentos, notas y audios; conserva los originales; los organiza en dimensiones que surgen de la información; responde con citas y genera Word, PDF, Excel y ZIP.
- Piloto: un usuario y un espacio, completamente funcional (AC-18), 4 semanas.
- Evolución: varios usuarios con espacios privados y compartidos; el espacio ya es frontera de seguridad.
- Fuera de alcance: video (AC-13), interfaz web propia, edición de originales.

### 1.3 Documentos fuente
SGI-BASE-001 (docs/SGI-BASE-001_vision-requisitos.md) y los capítulos C01–C11 en docs/capitulos/. Si este documento y un capítulo difieren, manda el capítulo hasta que se corrija aquí.

### 1.4 Convenciones
Los identificadores de decisiones se conservan del capítulo que las tomó. "Debe" indica obligación; "puede", opción. Toda tecnología queda detrás de una interfaz propia (AC-07).

### 1.5 Glosario
| Término | Significado |
| --- | --- |
| Espacio | Conjunto aislado de información con propósito, miembros y permisos; frontera de seguridad |
| Elemento | Unidad de información recibida |
| Versión | Estado de un elemento en un momento; la anterior queda histórica (AC-05) |
| Original | Archivo tal como llegó, por huella SHA-256; del audio, su transcripción exacta (AC-12) |
| Extracción | Lo leído literalmente de un original |
| Interpretación | Lo deducido por el sistema o la IA |
| Dimensión | Eje de clasificación que surge de la información |
| Entidad | Cosa nombrada que se repite entre elementos |
| Afirmación | Dato con vigencia atribuido a una fuente |
| Evento | Registro inmutable de algo que pasó |
| Fragmento | Unidad indexada y citada |
| Pregunta / aviso | Formas de intervención del usuario (AC-09) |
| Grupo de cuentas | Las 3 o 4 cuentas gratuitas de originales (AC-16) |

## 2. Restricciones y acuerdos

| Id | Obliga a | Sección |
| --- | --- | --- |
| AC-01 | Espacio vacío con descripción de propósito | §4, §8 |
| AC-02 | Clasificación multidimensional emergente | §4, §8 |
| AC-03 | Intervención según qué se clasifica y su efecto | §8 |
| AC-04 | Originales no se borran en uso normal | §4, §5 |
| AC-05 | Cambios como versiones, nunca sobrescritura | §4 |
| AC-06 | Sin Notion, Obsidian ni Markdown como formato central | — |
| AC-07 | Tecnologías solo desde C10 y tras interfaces | §13 |
| AC-08 | Maestro + capítulos → SDD → ADR y requisitos | §1.3, §15 |
| AC-09 | Pregunta y aviso | §8, §10 |
| AC-10 | Contradicciones solo con solapamiento | §8 |
| AC-11 | Autoridad: usuario > originales > notas > IA | §4, §8 |
| AC-12 | Del audio se conserva la transcripción | §5, §7 |
| AC-13 | Sin video | §7 |
| AC-14 | Contexto de conversación por inactividad o tema | §7, §10 |
| AC-15 | Depuración solo por decisión del usuario | §5 |
| AC-16 | Originales en grupo de 3–4 cuentas, cada uno en dos | §5 |
| AC-17 | ISO/IEC 25010 y SonarQube; métricas obligatorias | §14 |
| AC-18 | Piloto completamente funcional | §14 |
| AC-19 | Máximo una pregunta por envío en promedio | §8, §10 |
| AC-20 | IA escalonada; sensible solo a pago; sin sumar cupos | §11, §13 |
| AC-21 | Marcar lo sensible es responsabilidad del usuario | §11 |

Restricciones operativas: alojamiento y almacenamiento en USD 0; IA con tope de USD 5 al mes (provisional); núcleo en 512 MB y sin disco propio; igual en Oracle, Render + Neon y PC; mantenible por una persona.

## 3. Arquitectura general

Un solo núcleo con lógica; datos, originales e IA fuera de él. Componentes: Usuario (Telegram) ↔ Canal (Bot API propia o pública) ↔ Núcleo (adaptador, colas y tareas, ingesta, clasificación, recuperación, generación, enrutador de IA, servidor MCP) ↔ PostgreSQL o Neon, grupo de cuentas de originales e IA externa; Claude externo ↔ servidor MCP (solo lectura).

### 3.1 Componentes
| Componente | Responsabilidad | Capítulo |
| --- | --- | --- |
| Canal | Recibir y enviar; servidor propio de Bot API donde hay sitio | C07 |
| Adaptador del canal | Mensajes normalizados; contexto (AC-14); avisos | C04, C07 |
| Colas y tareas | Tres colas, estados, reintentos, idempotencia en PostgreSQL | C04, C10 |
| Ingesta | E1–E9 | C04 |
| Organización | Dimensiones, entidades, preguntas, contradicciones | C05 |
| Recuperación | Filtro, búsqueda híbrida, expansión | C03 |
| Generación | Word, PDF, Excel, ZIP con citas | C06 |
| Enrutador de IA | Proveedor por tarea, cupo, tope, sensibilidad | C08, C10 |
| Servidor MCP | Solo lectura para Claude externo | C10 |
| Almacén de originales | Grupo de cuentas, doble copia, cifrado | C02 |
| Base de datos | Modelo, eventos, índices, colas | C01, C03 |

### 3.2 Despliegue
| Pieza | Oracle o PC | Nube distribuida |
| --- | --- | --- |
| Núcleo | Contenedor | Render |
| Canal | Bot API propia en contenedor | Bot API pública (20 MB) |
| Base | PostgreSQL en contenedor | Neon |
| Originales | Grupo de cuentas | Grupo de cuentas |

### 3.3 Flujos
1. Recibir: canal → adaptador → "recibido" con dos copias → ingesta → "organizado" con aviso o pregunta.
2. Preguntar: recuperación → contexto por niveles → modelo → respuesta con citas.
3. Generar: recuperación → skill o plantilla → documento → verificación → enlace de 30 minutos.
4. Informe externo: Claude → MCP → lectura del espacio → informe con la skill del usuario.

## 4. Modelo de información y esquema de datos

Fuente: C01 (DM-01 a DM-15, RF-01 a RF-10).

### 4.1 Reglas
- Todo lleva espacio_id; filtro en el código y seguridad por filas de PostgreSQL (RF-06).
- UUID v7; el archivo además por huella SHA-256 única (RF-01).
- Eventos y versiones de solo inserción; cambios de estado con evento en la misma transacción.
- Atributos emergentes en JSON indexado.
- Tres tiempos: acontecimiento (precisión y origen), registro, validez desde/hasta (RF-07).
- Claves de idempotencia únicas (RF-08).

### 4.2 Tablas
| Capa | Tabla | Columnas clave |
| --- | --- | --- |
| Contexto | espacio | nombre, propósito, sensible |
| Contexto | usuario | id en el canal, nombre, estado |
| Contexto | membresia | usuario, espacio, rol, permisos |
| Recepción | contexto_conversacion | espacio, usuario, abierto, cerrado, motivo |
| Recepción | recepcion | canal, id del mensaje, remitente, texto, intención, contexto, estados |
| Recepción | tarea | tipo, objetivo, cola, estado, intentos, error, costo, clave, bloqueado_hasta |
| Contenido | archivo | huella única, tamaño, formato, estado, última verificación |
| Contenido | ubicacion_archivo | archivo, cuenta, referencia, verificada en |
| Contenido | elemento | tipo, título, acontecimiento, vigencia, versión vigente, sensible |
| Contenido | version | elemento, número, archivo o texto, nombre original, recepción, operación, base |
| Contenido | extraccion / interpretacion | versión, tipo, procesador, configuración, idioma, estado, contenido |
| Contenido | fragmento | origen, localizador, texto, orden, vector, tsvector |
| Conocimiento | dimension | nombre, descripción, estado |
| Conocimiento | entidad | nombre, alias, dimensión, tipo, fecha, fusionada en |
| Conocimiento | afirmacion | enunciado, fragmento, tipo de fuente, contexto, validez, vigencia |
| Conocimiento | relacion | origen, destino, tipo (17), estado, confianza, evidencia, motivo |
| Conocimiento | aclaracion | pregunta, respuesta, decisiones afectadas |
| Salida | resultado | solicitud, instrucciones, skill, fuentes con versión, archivo |
| Salida | exportacion | contenido y origen de cada archivo |
| Registro | evento | fecha, actor, acción, objetivo, antes, después, motivo, fuente |
| Operación | uso_ia | proveedor, modelo, tarea, tokens, costo, fecha |

Relaciones polimórficas (tipo + id) con índices en ambos sentidos (RF-09).

### 4.3 Estados y vocabularios
- Vigencia: vigente, histórica, sustituida, descartada, pendiente de validación, en contradicción, desconocida.
- Lo propuesto: propuesta, confirmada, rechazada, reemplazada.
- Operaciones: creación, modificación, corrección, ampliación, sustitución, anulación, depuración, restauración.
- Relaciones (lista cerrada): pertenece a, hace referencia a, es evidencia de, es versión de, sustituye a, corrige a, amplía a, contradice a, se deriva de, está relacionado con, ocurrió durante, fue producido por, es de tipo, es material de, usa como fuente, posible duplicado de, contenido en.
- Autoridad (AC-11): usuario > original > nota > interpretación.

### 4.4 Consultas en el tiempo
Por registro: reproducir eventos hasta la fecha. Por validez: filtrar por validez desde/hasta.

### 4.5 Exportación y reconstrucción
Datos estructurados en JSON Lines (RF-05); índices reconstruibles desde fragmentos (RF-04).

## 5. Almacenamiento de originales

Fuente: C02, C10 (DT-05).

### 5.1 Dimensionamiento
Diseño para 80 GB y soporte de 800 GB (DA-01). MEGA + Drive + Box dan unos 22 GB útiles con doble copia; antes de llenarse: depuración, cuarta cuenta o D3-O. Avisos al 70 % y 85 %.

### 5.2 Interfaz
| Operación | Comportamiento |
| --- | --- |
| guardar | Cifra y sube a dos cuentas; confirma cuando ambas coinciden |
| leer | Primera copia sana, descifra y verifica; si falla usa la otra y repara |
| verificar | Compara huellas |
| borrar | Solo en depuración confirmada |
| espacio | Ocupación por cuenta |

### 5.3 Colocación
Dos cuentas de proveedores distintos con más espacio libre; objetos nombrados por huella; ubicaciones en ubicacion_archivo; sin enlaces públicos.

### 5.4 Cifrado
Cifrado de sobre: clave aleatoria por archivo (AES-256-GCM) cifrada con la clave maestra y guardada en la base.

### 5.5 Ciclo de conservación
Temporal y huella → si existe, no se sube → si no, cifrar y subir a dos cuentas con reintentos → al coincidir ambas, "recibido" y se libera el temporal; el audio espera su transcripción verificada. En Render, si se reinicia antes, se descarga otra vez del canal.

### 5.6 Copias
| Qué | Cómo | Frecuencia | Retención |
| --- | --- | --- | --- |
| Originales | Dos cuentas | Al conservar | Hasta depurar |
| Base | Volcado cifrado | Diaria | 30 diarias, 12 mensuales, anuales |
| Eventos | Copia cifrada | Cada hora | Igual |
| Índices y temporales | No se copian | — | Se reconstruyen |

Verificación al conservar, mensual (5 %) y trimestral completa; restauración ensayada cada trimestre. Riesgo aceptado: perder a la vez las dos cuentas de un archivo.

### 5.7 Depuración (AC-15)
Solo la inicia el usuario: lista por dimensiones con tamaño y citas, elección conservar/descargar/borrar, paquete de descarga, confirmación con conteo y GB, borrado en ambas copias con evento por archivo. Por defecto se conservan texto y organización.

## 6. Recuperación

Fuente: C03 (DR-01 a DR-08).

Tipos: R1 archivo, R2 por criterios, R3 conjunto relacionado, R4 dato, R5 historial, R6 insumo.

Tubería: interpretar con modelo pequeño a consulta estructurada validada → preguntar si es ambiguo → filtrar en SQL → ordenar con texto en español y vectores (50 mejores cada uno, RRF con constante 60) → expandir por relaciones → verificar (modelo pequeño sobre 10 candidatos en R4 y R6) → entregar. Sin resultados, se relaja primero el rango temporal y luego las entidades inferidas.

Fragmentos: imagen entera; secciones de PDF o bloques con solapamiento; página escaneada; hoja con encabezado; diapositiva; segmentos de transcripción; mensaje; afirmación. Encabezado de contexto antepuesto, tsvector en español, vector en media precisión con HNSW.

Entrega: 1–5 archivos sueltos; más, ZIP o enlace de 30 minutos; más de 30 resultados, resumen y pregunta.

Contexto para IA en tres niveles (fichas, fragmentos, documento completo a pedido), presupuesto por solicitud, citas obligatorias, sensibles fuera de niveles gratuitos.

Metas: acierto del primero ≥ 90 %; exhaustividad ≥ 95 %; precisión ≥ 90 %; fuente correcta ≥ 90 %; sin fuente 0; interpretación ≥ 95 %.

## 7. Ingesta y procesamiento

Fuente: C04 (DI-01 a DI-08).

| Etapa | Qué hace | IA |
| --- | --- | --- |
| E1 Recepción | Registra y verifica remitente | No |
| E2 Conservación | Dos copias verificadas | No |
| E3 Intención | Incorporar, consultar, responder, corregir, instruir | Pequeño |
| E4 Elementos | Elemento y versión o duplicado | No |
| E5 Extracción | Texto, OCR, transcripción, tablas | Solo sin alternativa |
| E6 Interpretación | Descripción | Sí |
| E7 Organización | §8 | Sí |
| E8 Indexación | Fragmentos y vectores | Vectores |
| E9 Confirmación | "Organizado" | No |

Tareas en la tabla tarea con estados pendiente, en curso, hecha, reintentar, fallida, no soportada, en espera del usuario; tomadas con bloqueo de fila que salta las bloqueadas. Colas: recepción (alta), procesamiento (media, consultas primero), sincronización (baja). Reintentos 1, 5, 15, 60 minutos y luego cada 6 horas. Claves: canal + conversación + mensaje; huella + cuenta; huella + procesador + versión + configuración; versión + clasificador; fragmento + método.

Procesadores: texto; foto (metadatos, OCR, descripción); PDF con texto; PDF escaneado (OCR local, IA si es baja calidad); Word; Excel y CSV; presentación; audio (transcripción verificada); ZIP; video no; otros conservados como no soportados. Archivos con contraseña esperan al usuario y la contraseña no se guarda.

Avisos: "recibido" tras E2; "organizado" al cerrar el contexto; fallos de inmediato.

## 8. Organización y clasificación

Fuente: C05 (DC-01 a DC-09).

Propuestas con confianza y evidencia: título, fecha, acontecimiento, valores de dimensiones, entidades, relaciones, afirmaciones (solo AC-10). Paquete sin IA: propósito, lo nuevo, contexto, catálogo, hasta 10 candidatos, aclaraciones. Respuesta de IA en JSON validado; un reintento y luego revisión.

Proceso: proponer → reutilizar o crear (exacta, alias por pregunta salvo tipeo, entidad nueva con aviso, dimensión nueva solo si el usuario la nombró) usando trigramas y distancia de edición → comparar si hay solapamiento → política (nombrado se aplica, inferido claro se avisa, ambiguo se pregunta) → registrar → avisar. Jerarquía en vez de duplicar; señal con más de 8 dimensiones.

Versiones por tipo, título, entidades y contenido parecido. Contradicciones por asunto (entidad + atributo) con solapamiento; versión posterior sustituye; mal registro corrige; fuentes distintas por AC-11 o pregunta.

Aprendizaje por aclaraciones guardadas; aviso corregido más del 20 % en 30 decisiones pasa a pregunta; tope de una pregunta por envío.

Metas: asignación ≥ 90 %; fecha ≥ 95 %; duplicadas ≤ 5 %; preguntas ≤ 1; versiones ≥ 90 %; contradicciones ≥ 90 %; falsas ≤ 10 %; originales modificados 0.

## 9. Generación y exportación

Fuente: C06, C10 (DT-07).

Formatos: Word (python-docx), PDF (WeasyPrint), Excel (openpyxl), ZIP; presentaciones en PDF.

Dos caminos: A, Claude externo por MCP con la skill del usuario; B, interno por el canal. Skills como archivos de instrucciones versionados, compartidos por ambos.

Flujo interno: estructura (propuesta visible solo con más de cinco secciones) → recuperar por sección → redactar con citas por id → verificar → formato → entregar con paquete. Evidencias por relación, máximo 3 por actividad por defecto; citas [n] con sección de fuentes; contradicciones advertidas.

Verificación: abre, citas existen, toda afirmación con cita, fuente dice lo afirmado, imágenes incluidas, vigencia, nada depurado, paquete por huellas. Paquetes con documento, evidencias, fuentes e indice.csv. Trazabilidad completa y versiones.

Metas: respaldadas 100 %; citas fieles ≥ 95 %; evidencias ≥ 95 %; archivos válidos 100 %; paquetes 100 %; contradicciones como hechos 0; útil sin rehacer ≥ 80 %.

## 10. Canal e interfaz

Fuente: C07, C10 (DT-03).

Adaptador de mensajes normalizados (origen, remitente, texto, adjuntos, respuesta a, fecha) y respuestas (aviso, pregunta con botones, 1–5 archivos, paquete o enlace, respuesta con citas).

Webhook con token secreto en las tres opciones; el núcleo responde solo tras registrar E1; Telegram retiene 24 horas. Límites: servidor propio sin límite de descarga y 2000 MB de envío; pública 20 MB y 50 MB. Fotos recomprimidas registradas.

Usuarios por id numérico; administrador y miembro; /invitar con código de un uso de 24 horas; /start código; /revocar; /usuarios; desconocidos no procesados; 5 fallos bloquean 24 horas; solo chats privados. Atajos /pendientes, /deshacer, /depurar, /estado.

Metas: autorizados registrados 100 %; desconocidos procesados 0; "recibido" ≤ 30 s hasta 20 MB; archivos aceptados que llegan 100 %; entregas completas 100 %.

## 11. Seguridad y privacidad

Fuente: C08 (DS-01 a DS-10).

Amenazas A1 a A9. Seis permisos; depurar y administrar solo administrador. Filtro único: repositorio que exige espacio, seguridad por filas, índices filtrados, contexto de IA sin mezclar, MCP con rol de solo lectura y token por espacio.

Secretos fuera del código (variables o archivo restringido; secretos de Render), mínimo privilegio, rotación; disco cifrado en Oracle y PC; clave maestra con copia en gestor de contraseñas y papel, probada cada trimestre.

IA: mínimo necesario por tarea; DS-10 para lo marcado sensible; registro de envíos sin contenido. Instrucciones ocultas: contenido delimitado, salidas en formato fijo validado, acciones solo del núcleo, MCP sin escritura.

Enlaces firmados con HMAC de 30 minutos; en Oracle y PC por proxy o túnel HTTPS, única exposición. Registros sin contenido y alertas. Ley 1581 de 2012 (no es asesoría legal).

Metas: fugas 0; secretos expuestos 0; sin cifrar 0; sensibles a IA no permitida 0; acciones por documentos 0; registros con contenido 0; descifrado exitoso; vulnerabilidades críticas 0.

## 12. Operación y despliegue

Fuente: C09.

Orden (AC-22): Render + Neon → Oracle Always Free (P-01 pendiente) → PC (Toshiba i3-2350M, 8 GB, SSD, Linux) → servidor de pago.

Contenedores: en Oracle o PC, núcleo, postgres con pgvector, telegram-bot-api y proxy o túnel; en Render, núcleo y base en Neon. Imagen multiarquitectura; configuración por variables de entorno.

Metas: detección ≤ 15 min; recuperación ≤ 4 h; disponibilidad ≥ 99 %; originales perdidos 0; datos ≤ 1 h. Reinicio automático, latido externo cada 5 minutos, revisión interna, recuperación ensayada cada trimestre.

Actualizaciones con instantánea, prueba rápida y vuelta atrás; migraciones versionadas y reversibles; mantenimiento mensual de 30 minutos. Costos USD 0 salvo IA con tope de USD 5 y alertas al 50, 80 y 100 %.

## 13. Tecnologías, módulos e interfaces

| Responsabilidad | Elección |
| --- | --- |
| Lenguaje | Python asíncrono, un proceso |
| Colas | PostgreSQL con bloqueo de filas |
| Canal | python-telegram-bot + servidor oficial de Bot API |
| Base y búsqueda | PostgreSQL + texto en español + pgvector; Neon |
| Originales | MEGA + Drive + Box vía rclone o clientes oficiales; AES-256-GCM |
| IA | Gemini Flash-Lite gratuito; DeepSeek o Qwen; informes con el modelo del usuario |
| Transcripción | Gemini; faster-whisper en Oracle |
| Documentos | python-docx, openpyxl, WeasyPrint, zipfile |
| Despliegue y calidad | Docker; SonarQube e integración continua |

Descartados: TypeScript, Go, Rust como lenguaje principal (posible módulo vía PyO3), Elasticsearch u OpenSearch, base vectorial aparte, SQLite, Spark SQL, LibreOffice, pytranscript.

Módulos: dominio (reglas puras), aplicacion (casos de uso), puertos, adaptadores, trabajadores, config. Dependencias hacia adentro.

Puertos: Canal, Repositorio, Cola, Almacén, IA (describir, clasificar_extraer, redactar, transcribir, vectorizar, con costo), Enrutador de IA, Generador, Reloj.

Servidor MCP: buscar, leer_elemento, listar_entidades, historial, enlace_original; token por espacio; solo lectura; registrado.

## 14. Calidad y pruebas

Fuente: C11. Niveles unitarias, integración, extremo a extremo, seguridad, recuperación, rendimiento y calidad de recuperación; IA con dobles y lote real antes de entregar; corpus ficticio con 30–50 preguntas. SonarQube como compuerta alineada con ISO/IEC 25010 (0 críticos, calificación A, deuda ≤ 5 %, complejidad ≤ 15, duplicación ≤ 3 %, cobertura ≥ 80 %, puntos sensibles revisados), evaluación según 25023 y 25040. Piloto de 4 semanas con todas las metas en verde; correcciones sobre la marcha.

## 15. Trazabilidad y pendientes

| Familia | Capítulo | Sección |
| --- | --- | --- |
| DM, RF | C01 | §4 |
| DA, RA | C02 | §5 |
| DR | C03 | §6 |
| DI | C04 | §7 |
| DC | C05 | §8 |
| DG | C06 | §9 |
| DK | C07 | §10 |
| DS | C08 | §11 |
| DO | C09 | §12 |
| DT | C10 | §13 |
| PA | C11 | §14 |

Decisiones nuevas: SD-01 UUID v7 y seguridad por filas; SD-02 JSON Lines; SD-03 cifrado de sobre AES-256-GCM; SD-04 objetos por huella y avisos 70/85 %; SD-05 RRF 60 sobre 50 y HNSW en media precisión; SD-06 JSON validado de la IA; SD-07 webhook con token secreto; SD-08 enlaces HMAC y túnel HTTPS; SD-09 puertos y adaptadores; SD-10 MCP de solo lectura con token por espacio.

Pendientes: registro en Oracle; probar rclone; proveedor de pago para sensibles; modelo de vectores; límites de Gemini en vivo; túnel o proxy HTTPS gratuito; dónde corre SonarQube; corpus de prueba.

Siguientes: ADR, requisitos funcionales y no funcionales con trazabilidad a pruebas, guía de despliegue.

## 16. Ampliación: espacios privados y compartidos con políticas (11-dic-2026)

Aprobada como AC-24 y ADR-023; detalle completo en SGI-AMP-001_espacios-politicas.md, que manda sobre este resumen.

- Espacios privados (uno como máximo por usuario, solo a pedido y con aprobación del administrador del sistema) y compartidos (creados por el administrador del sistema; su administrador invita dentro del máximo de miembros; el invitado solo accede a ese espacio).
- Política por espacio: cuota física (5 GB), copias 1 o 2 (ADR-022), tipos, tamaño máximo (50 MB), parte del tope de IA, sensible, máximo de miembros (5).
- Aplicación en E1 con reserva atómica y verificación del tipo real en E2 (amplía §7.1); espacio activo por conversación (amplía §10).
- Tablas nuevas: politica_espacio, politica_sistema, solicitud_privado, reserva_cuota, uso_espacio, sesion_canal; cambios en espacio e invitacion (amplía §4.2).
- Contexto: uso personal de hasta 3 personas, con miras a ofrecerse como servicio.
