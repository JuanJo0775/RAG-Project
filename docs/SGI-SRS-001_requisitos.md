# SGI-SRS-001 · Requisitos funcionales y no funcionales

Estado: aprobado (06-dic-2026). Deriva de SGI-SDD-001 y SGI-ADR.

## 1. Convenciones

- Identificadores: RQF-xx funcionales y RNF-xx no funcionales (RF-01 a RF-10 de C01 son requisitos de representación física).
- Prioridad: P1 obligatorio para aceptar el piloto (AC-18); P2 deseable en el piloto; P3 fase posterior.
- Verificación: U unitaria, I integración, E extremo a extremo, S seguridad, R recuperación, D rendimiento, C calidad con el corpus, Q SonarQube (C11).
- Origen: decisión o sección del SDD. Cada requisito tiene al menos una prueba que lo nombra (PA-01).
- Redacción: "El sistema debe…", omitido al inicio de cada fila.

## 2. Requisitos funcionales

### 2.1 Recepción y conservación

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-01 | Registrar cada mensaje autorizado con clave de idempotencia; un reenvío no crea registros | P1 | I, E | DI-01, RF-08 |
| RQF-02 | Conservar cada archivo en las copias configuradas (1 en el MVP, ADR-022; 2 en proveedores distintos), verificadas por huella, antes de "recibido" | P1 | I, E | DA-05, DI-07 |
| RQF-03 | No volver a subir un archivo cuya huella existe | P1 | I | ADR-001 |
| RQF-04 | Cifrar cada archivo antes de subirlo con clave propia protegida por la clave maestra | P1 | I, S | ADR-007 |
| RQF-05 | Clasificar la intención (incorporar, consultar, responder, corregir, instruir); solo incorporar crea elementos | P1 | U, C | DM-12 |
| RQF-06 | Agrupar mensajes en contextos cerrados por inactividad configurable o cambio de tema | P1 | I | AC-14 |
| RQF-07 | Extraer texto, OCR, tablas y metadatos por formato (SDD §7.5) | P1 | I | DI-05 |
| RQF-08 | Transcribir audio con marcas de tiempo, verificar cobertura y solo entonces descartarlo | P1 | I | AC-12 |
| RQF-09 | Rechazar videos con aviso | P1 | E | AC-13 |
| RQF-10 | Conservar formatos no soportados como tareas no soportadas | P2 | I | DI-05 |
| RQF-11 | Pedir la contraseña de un archivo protegido, usarla una vez y no guardarla | P2 | I, S | C04 §6 |
| RQF-12 | Tratar cada archivo de un ZIP como elemento contenido en el ZIP | P2 | I | C04 §6 |
| RQF-13 | Reintentar con espera creciente y recuperar tareas de trabajadores caídos | P1 | I, R | DI-04 |
| RQF-14 | Enviar "recibido" al conservar y "organizado" al cerrar el contexto; fallos de inmediato | P1 | E | DI-08 |

### 2.2 Organización

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-15 | Iniciar cada espacio vacío pidiendo solo su propósito | P1 | E | AC-01 |
| RQF-16 | Proponer título, fecha, acontecimiento, dimensiones, entidades y relaciones con confianza y evidencia | P1 | C | DC-01 |
| RQF-17 | Reutilizar dimensiones y entidades por nombre o alias antes de crear | P1 | U, C | DC-03 |
| RQF-18 | Aplicar lo nombrado, avisar lo inferido claro, preguntar lo ambiguo; ≤ 1 pregunta por envío en promedio | P1 | C | AC-09, AC-19 |
| RQF-19 | Detectar versiones y registrarlas como evolución | P1 | C | DC-05, AC-05 |
| RQF-20 | Detectar contradicciones por asunto con solapamiento; resolver por autoridad o pregunta | P1 | U, C | AC-10, AC-11 |
| RQF-21 | Guardar aclaraciones y rechazos y usarlos después | P1 | I | DC-07 |
| RQF-22 | Pasar a pregunta un aviso corregido más del 20 % en 30 decisiones | P2 | U | DC-07 |
| RQF-23 | Deshacer la última clasificación automática con /deshacer | P2 | E | DK-06 |

### 2.3 Recuperación

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-24 | Convertir cada consulta en consulta estructurada validada | P1 | U, C | DR-01 |
| RQF-25 | Filtro exacto, búsqueda textual y semántica con RRF y expansión por relaciones | P1 | I, C | ADR-005 |
| RQF-26 | Atender R1 a R6, con historial por registro y por validez | P1 | C | C03, RF-07 |
| RQF-27 | Entregar lo vigente e informar histórico, contradicho o depurado | P1 | C | DR-05 |
| RQF-28 | 1–5 archivos sueltos; más como ZIP o enlace; más de 30, resumen y pregunta | P1 | E | DR-07 |
| RQF-29 | Relajar filtros sin resultados e informar cuál | P2 | I | C03 §3 |
| RQF-30 | Responder datos siempre con fuente citada | P1 | C | DR-06 |

### 2.4 Generación

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-31 | Generar Word, PDF, Excel y ZIP; presentaciones en PDF | P1 | E | DG-01 |
| RQF-32 | Informes con skills o plantillas versionadas elegidas por nombre | P1 | E | ADR-012 |
| RQF-33 | Citar cada afirmación factual y adjuntar fuentes | P1 | C | DG-05 |
| RQF-34 | Verificar el resultado antes de entregar e informar faltantes | P1 | I, C | DG-06 |
| RQF-35 | Paquetes con estructura fija, índice y originales verificados | P1 | I | DG-07 |
| RQF-36 | Versionar resultados y avisar si sus fuentes dejaron de ser vigentes | P2 | I | DG-08 |
| RQF-37 | Servidor MCP de solo lectura por espacio (buscar, leer_elemento, listar_entidades, historial, enlace_original) | P1 | I, S | ADR-012 |

### 2.5 Canal y usuarios

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-38 | Identificar por id numérico e ignorar desconocidos salvo /start con código | P1 | S | DK-05 |
| RQF-39 | Invitar con código de un uso (24 h), revocar al instante, listar usuarios | P1 | E | DK-05 |
| RQF-40 | Bloquear 24 h tras 5 códigos fallidos | P1 | S | DK-05 |
| RQF-41 | Preguntas con botones y respuesta libre, agrupadas, recordatorio único a 7 días | P1 | E | DK-06 |
| RQF-42 | Aplicar la corrección al elemento del mensaje citado | P1 | E | C07 §6 |
| RQF-43 | Registrar fotos recomprimidas y promover la versión como archivo | P2 | I | DK-04 |
| RQF-44 | Mostrar /estado y /pendientes | P1 | E | C07, C09 |

### 2.6 Depuración y administración

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-45 | Depurar solo a pedido del administrador con lista, elección, descarga, confirmación, borrado doble y evento por archivo | P1 | I, E | AC-15 |
| RQF-46 | Conservar por defecto texto y organización de lo depurado | P1 | I | AC-15 |
| RQF-47 | Exportar datos estructurados en JSON Lines | P2 | I | SD-02 |
| RQF-48 | Reconstruir índices desde fragmentos | P1 | R | RF-04 |
| RQF-49 | Marcar espacios o elementos como sensibles | P1 | S | DS-10 |
| RQF-50 | Varios espacios y miembros con los seis permisos | P1 (antes P3; ver 2.7) | S | DS-02, ADR-023 |

### 2.7 Espacios y políticas (SGI-AMP-001, 11-dic-2026)

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-51 | Crear un privado solo cuando el administrador del sistema aprueba la solicitud; uno como máximo por usuario | P1 | E, S | ADR-023 |
| RQF-52 | Crear compartidos; el administrador del sistema y el del espacio invitan y quitan miembros dentro del máximo | P1 | E, S | ADR-023 |
| RQF-53 | Espacio activo por conversación, cambio con /espacio, indicado en cada aviso | P1 | E | ADR-023 |
| RQF-54 | Rechazar en E1 tipo no permitido, tamaño excesivo o falta de cuota, con aviso y sin afectar el resto del mensaje | P1 | I, E | ADR-023 |
| RQF-55 | Verificar en E2 el tipo real por contenido | P1 | I, S | ADR-023 |
| RQF-56 | Reservar cuota de forma atómica y liberarla si la conservación falla | P1 | I | ADR-023 |
| RQF-57 | Avisar al 80 % y 95 % de la cuota | P1 | I | ADR-023 |
| RQF-58 | Mostrar uso por espacio, suma de cuotas y capacidad del grupo; advertir sobreasignación | P1 | E | ADR-023 |
| RQF-59 | Parte del tope de IA por espacio con la degradación del tope global | P2 | I | ADR-023 |
| RQF-60 | Registrar cada cambio de política o de miembros como evento | P1 | I | ADR-023 |
| RQF-61 | Cambiar entre 1 y 2 copias por espacio, cuota en espacio físico, advertir y registrar el riesgo, reponer o retirar segundas copias por la cola | P1 | I, R | ADR-022, ADR-023 |


### 2.8 Espacios de trabajo y autenticación (SGI-AMP-002, 11-dic-2026)

RQF-51, RQF-52 y RQF-58 quedan reemplazados por los siguientes.

| Id | Requisito | Prio. | Verif. | Origen |
| --- | --- | --- | --- | --- |
| RQF-62 | Registrar usuarios por invitación de la administración y, si está activa, por solicitud aprobada | P1 | E, S | ADR-024 |
| RQF-63 | Estados de usuario pendiente, activo, suspendido y revocado | P1 | I, S | ADR-024 |
| RQF-64 | Asignación de nube y límites por usuario fijados por la administración | P1 | E | ADR-024 |
| RQF-65 | Crear, redimensionar y borrar espacios dentro de la asignación y del máximo | P1 | I, E | ADR-024 |
| RQF-66 | Invitar usuarios activos a un compartido dentro del máximo y quitarlos con corte inmediato | P1 | I, S | ADR-024 |
| RQF-67 | Control con código TOTP, sesión de 15 min, borrado del mensaje, bloqueo tras 5 fallos y códigos de respaldo | P1 | S | ADR-025 |
| RQF-68 | PIN o TOTP opcionales para usuarios, con bloqueo tras 5 fallos | P2 | S | ADR-025 |
| RQF-69 | Asignado frente a nube real por usuario y en total | P1 | E | ADR-024 |
| RQF-70 | Borrar un archivo con todo lo suyo, con papelera de 7 días; un invitado solo lo que envió | P1 | E, S | ADR-042 |
| RQF-71 | Renombrar un tema y, con confirmación, unirlo con otro | P2 | E | ADR-043 |
| RQF-72 | Cambiar el nombre de un espacio propio, y tener en una sola pantalla todo lo del espacio | P2 | E | ADR-024 |
| RQF-73 | Marcar un archivo como sensible desde su ficha, para que no se ofrezca fuera | P2 | E, S | DS-10 |
| RQF-74 | Mover un archivo a otro espacio propio, sin perderlo si el destino no lo admite | P2 | E | ADR-044 |
| RQF-75 | Un chat de IA puede proponer cambios que solo se hacen si la persona los confirma en el bot | P2 | E, S | ADR-045 |
| RQF-76 | Varias claves para chats de IA, cada una para uno o varios, que se renuevan y quitan por separado | P2 | E, S | ADR-046 |
| RQF-77 | Un chat conectado pide un documento Word o PDF con tablas y las fotos guardadas pegadas, y lo descarga desde el mismo chat | P2 | E, S | ADR-048 |
| RQF-78 | La administración ve cuánto ocupa cada nube y conecta otra desde el bot, escribiendo la clave en una página de un solo uso | P2 | E, S | ADR-049 |
| RQF-79 | En el bot se ven los chats conectados a un espacio y se desconecta uno sin afectar a los demás ni a las claves | P2 | E, S | ADR-046 |
| RQF-80 | La administración enlaza desde el bot un canal privado de Telegram que guarda segundas copias cifradas de hasta 20 MB, nunca la única | P2 | E, S | ADR-050 |
| RQF-81 | La administración desconecta una nube desde el bot; antes se mudan sus archivos a otra, verificados, y no se hace si no caben; la salida se puede cancelar y una cuenta conectada puede volver a entrar sin desconectarse | P2 | E, S | ADR-051 |
| RQF-82 | MEGA se conecta desde el bot, como Koofr | P2 | E, S | ADR-049 |
| RQF-83 | Google Drive y Box se conectan desde el bot, también desde el celular (Box sin crear una aplicación), y el sistema puede arrancar sin ninguna nube | P2 | E, S | ADR-052, ADR-054 |
| RQF-84 | El texto que la persona dice de un archivo (respondiéndole, o una nota que habla de él) queda ligado a ese archivo y sirve para encontrarlo | P2 | E | ADR-055 |
| RQF-84 | Un archivo de hasta 200 MB enviado en el chat se guarda, se devuelve y la IA lo entiende: un PDF con su texto o por tramos, un audio o una imagen subiéndolos al proveedor | P2 | E, S | ADR-053 |

## 3. Requisitos no funcionales (ISO/IEC 25010), todos P1

| Id | Característica | Requisito | Meta | Verif. | Origen |
| --- | --- | --- | --- | --- | --- |
| RNF-01 | Idoneidad | Acierto del primero (R1) | ≥ 90 % | C | DR-08 |
| RNF-02 | Idoneidad | Exhaustividad y precisión (R2, R3) | ≥ 95 % / ≥ 90 % | C | DR-08 |
| RNF-03 | Idoneidad | Fuente correcta (R4); respuestas sin fuente | ≥ 90 %; 0 | C | DR-08 |
| RNF-04 | Idoneidad | Interpretación de consultas | ≥ 95 % | C | DR-08 |
| RNF-05 | Idoneidad | Dimensiones y fecha correctas | ≥ 90 % / ≥ 95 % | C | DC-09 |
| RNF-06 | Idoneidad | Entidades duplicadas | ≤ 5 % | C | DC-09 |
| RNF-07 | Idoneidad | Versiones y contradicciones detectadas; falsas | ≥ 90 %; ≤ 10 % | C | DC-09 |
| RNF-08 | Idoneidad | Respaldadas; citas fieles; evidencias pertinentes | 100 %; ≥ 95 %; ≥ 95 % | C | C06 |
| RNF-09 | Idoneidad | Archivos válidos y paquetes completos | 100 % | I | C06 |
| RNF-10 | Idoneidad | Resultados útiles sin rehacer | ≥ 80 % | C | C06 |
| RNF-11 | Desempeño | Aviso "recibido" hasta 20 MB | ≤ 30 s | D | C07 |
| RNF-12 | Desempeño | Memoria del núcleo | ≤ 512 MB | D | ADR-008 |
| RNF-13 | Desempeño | Base con volumen alto a 12 meses | ≤ 1 GB | D | ADR-004 |
| RNF-14 | Desempeño | Costo y tiempo por consulta y elemento | Se fijan en el piloto | D | C03, C04 |
| RNF-15 | Compatibilidad | Misma imagen en Oracle, Render + Neon y PC | 3 de 3 | E | ADR-008 |
| RNF-16 | Portabilidad | Reinstalación desde cero con la guía | ≤ 4 h | R | C09 |
| RNF-17 | Portabilidad | Originales legibles tras descifrar; datos exportables | Sí | I | RA-06, RF-05 |
| RNF-18 | Interacción | Preguntas por envío | ≤ 1 | C | AC-19 |
| RNF-19 | Interacción | Uso por lenguaje natural sin comandos obligatorios | Sí | E | DK-06 |
| RNF-20 | Fiabilidad | Disponibilidad mensual | ≥ 99 % | R | C09 |
| RNF-21 | Fiabilidad | Detección / recuperación | ≤ 15 min / ≤ 4 h | R | C09 |
| RNF-22 | Fiabilidad | Originales confirmados perdidos | 0 | R | AC-04 |
| RNF-23 | Fiabilidad | Pérdida de datos estructurados | ≤ 1 h | R | C09 |
| RNF-24 | Fiabilidad | Mensajes perdidos en caídas < 24 h | 0 | R | DK-02 |
| RNF-25 | Fiabilidad | Originales modificados | 0 | I | DC-09 |
| RNF-26 | Fiabilidad | Verificaciones de integridad y restauración trimestral | Exitosas | R | C02 |
| RNF-27 | Seguridad | Resultados de otro espacio | 0 | S | ADR-014 |
| RNF-28 | Seguridad | Secretos expuestos | 0 | S, Q | DS-03 |
| RNF-29 | Seguridad | Originales o instantáneas sin cifrar | 0 | S | ADR-007 |
| RNF-30 | Seguridad | Sensibles a IA no permitida | 0 | S | DS-10 |
| RNF-31 | Seguridad | Acciones por instrucciones de documentos | 0 | S | ADR-015 |
| RNF-32 | Seguridad | Registros con contenido | 0 | S | DS-09 |
| RNF-33 | Seguridad | Enlaces firmados que vencen a 30 min | 100 % | S | DS-08 |
| RNF-34 | Seguridad | Ensayo trimestral de descifrado | Exitoso | R | DS-05 |
| RNF-35 | Seguridad | Vulnerabilidades críticas abiertas | 0 | Q | DS-09 |
| RNF-36 | Mantenibilidad | Calificaciones SonarQube | A | Q | ADR-016 |
| RNF-37 | Mantenibilidad | Deuda técnica | ≤ 5 % | Q | ADR-016 |
| RNF-38 | Mantenibilidad | Complejidad cognitiva por función | ≤ 15 | Q | ADR-016 |
| RNF-39 | Mantenibilidad | Duplicación | ≤ 3 % | Q | ADR-016 |
| RNF-40 | Mantenibilidad | Cobertura núcleo y código nuevo | ≥ 80 % | Q | ADR-016 |
| RNF-41 | Mantenibilidad | Dominio sin dependencias de adaptadores | Sí | U | ADR-009 |
| RNF-42 | Costo | Alojamiento, almacenamiento y vigilancia | USD 0 | R | C09 |
| RNF-43 | Costo | Gasto de IA sobre el tope; alertas 50/80/100 % | 0; sí | I | DO-07 |
| RNF-44 | Costo | Al tope, seguir recibiendo y conservando | Sí | I | DO-07 |
| RNF-45 | Seguridad | Contenido de un privado visible para otro usuario, incluido el administrador | 0 | S | ADR-023 |
| RNF-46 | Fiabilidad | Archivos conservados por encima de la cuota | 0 | I | ADR-023 |
| RNF-47 | Seguridad | Invitados a un compartido con acceso a otro espacio | 0 | S | ADR-023 |
| RNF-48 | Seguridad | Miembros quitados que conservan algún acceso | 0 | S | ADR-024 |
| RNF-49 | Seguridad | Secretos de segundo paso en claro o en el chat sin borrar | 0 | S | ADR-025 |
| RNF-50 | Seguridad | Entradas a Control sin código válido | 0 | S | ADR-025 |

## 4. Restricciones y trazabilidad

Las tecnologías de ADR-004 a ADR-013 son restricciones; cambiarlas exige un ADR nuevo. Sin video, sin interfaz web propia en el piloto, sin sumar cupos de IA con varias cuentas, solo chats privados.

| Grupo | Cantidad | P1 | P2 | P3 |
| --- | --- | --- | --- | --- |
| Funcionales | 69 (3 reemplazados) | 58 | 11 | 0 |
| No funcionales | 50 | 50 | 0 | 0 |

Trazabilidad: SGI-BASE-001 y C01–C11 (origen) → SGI-SDD-001 (diseño) → SGI-ADR (restricciones) → plan de pruebas (cada caso nombra sus requisitos). Un requisito P1 sin prueba bloquea la aceptación del piloto.

Siguiente: guía de despliegue y plan de implementación por iteraciones.
