# SGI-BASE-001 · Capítulo 4: Ingesta y procesamiento

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 4 — Ingesta y procesamiento |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 3, 4, 13.5, 13.6 |

## 1. Propósito y alcance

Define el recorrido de cada mensaje desde que llega hasta que queda conservado, extraído, organizado e indexado: orden de los pasos, garantías de cada uno, reintentos y procesamiento por formato.

- **Regla principal (3.1.3):** conservar antes de procesar. Un fallo de la IA o de un procesador nunca hace perder un original.
- **Entradas:** C01 (recepción, intención, tareas, contexto de conversación, idempotencia), C02 (dos copias por huella, temporales), C03 (fragmentación e indexación).
- **Fuera de alcance:** lógica del clasificador (C05), canal (C07), despliegue (C09).
- **Sin tecnologías (AC-07):** procesadores por capacidad; motores y modelos en C10.

## 2. Recorrido de un mensaje

```text
TRAMO RÁPIDO (segundos; aviso "recibido")
E1 Recepción ─> E2 Conservación ─> E3 Intención ─> E4 Elementos
                (dos copias)       (consulta → C03)  (ya recuperable)
                                                          │
TRAMO LENTO (minutos, con reintentos; aviso "organizado") v
E8–E9 Indexar y avisar <─ E7 Organización <─ E6 Interpretación <─ E5 Extracción
```

Si E3 detecta una consulta, el mensaje pasa a C03. Una respuesta o corrección se aplica sobre lo ya registrado y no crea elementos.

## 3. Etapas y garantías

| Etapa | Qué hace | Qué garantiza al terminar | ¿Usa IA? |
| --- | --- | --- | --- |
| E1. Recepción | Recibe el mensaje y verifica remitente autorizado (C08) | Registro de recepción con clave de idempotencia; un reenvío no crea otro | No |
| E2. Descarga y conservación | Descarga al temporal, calcula la huella y copia a dos cuentas del grupo (C02) | Original a salvo en dos copias verificadas, o fallo marcado y reintento | No |
| E3. Intención y contexto | Determina si incorpora, consulta, responde, corrige o instruye; lo asocia al contexto de conversación | Consultas a C03, respuestas y correcciones aplicadas; solo "incorporar" sigue | Sí, modelo pequeño con el texto |
| E4. Creación de elementos | Crea elemento y versión, o detecta duplicado exacto por huella | Elemento recuperable por sus datos de recepción | No |
| E5. Extracción | Texto, OCR, transcripción, tablas | Extracción guardada con procesador y versión; audio transcrito, verificado y descartado (AC-12) | Solo sin alternativa convencional |
| E6. Interpretación | Describe imágenes y resume lo necesario para clasificar | Interpretación guardada y marcada como tal | Sí |
| E7. Organización | Propone fecha, entidades, dimensiones, relaciones, versiones y contradicciones (C05) | Relaciones propuestas o confirmadas y preguntas registradas | Sí |
| E8. Indexación | Fragmenta e indexa (C03) | Aparece en búsquedas textuales y semánticas | Solo para vectorizar |
| E9. Confirmación | Avisa con preguntas agrupadas | El usuario sabe qué se guardó y cómo se organizó | No |

E1 a E4 son rápidas y no dependen de proveedores de IA para conservar; E5 a E8 pueden esperar y reintentarse sin riesgo.

## 4. Tareas y estados

| Estado | Significado | Pasa a |
| --- | --- | --- |
| Pendiente | Creada, esperando turno | En curso |
| En curso | Tomada por un trabajador, con tiempo límite | Hecha, Reintentar, Fallida o No soportada |
| Hecha | Terminó y guardó su resultado | — |
| Reintentar | Causa temporal (red, límite del proveedor, servicio caído) | Pendiente tras espera creciente |
| Fallida | Agotó reintentos o causa permanente (archivo dañado) | Pendiente solo si se relanza |
| No soportada | No hay procesador para el formato | Pendiente al agregar el procesador |
| En espera del usuario | Necesita respuesta (contraseña, pregunta de E7) | Pendiente al recibirla |

- **Tiempo límite:** si un trabajador cae, la tarea vuelve a Pendiente al vencer; repetirla no duplica nada.
- **Dependencias:** E5 espera a E2; E6 y E7 a E5; E8 a E7. Un fallo bloquea solo lo que depende de él, no el resto del mensaje.

## 5. Colas, reintentos e idempotencia

| Cola | Contenido | Prioridad | Concurrencia |
| --- | --- | --- | --- |
| Recepción | E1 a E4 | Alta | Varios trabajadores |
| Procesamiento | E5 a E8 | Media; las consultas del usuario (C03) van antes que el fondo | Limitada por el cupo de cada proveedor de IA |
| Sincronización | Segunda copia, verificaciones, depuraciones confirmadas (C02) | Baja, salvo la segunda copia de originales nuevos | Pocos trabajadores |

**Reintentos:** causas temporales con espera creciente (por ejemplo, 1, 5, 15 y 60 minutos y luego cada 6 horas) hasta un máximo configurable; causas permanentes sin reintento y con aviso; se respeta la espera que pida el proveedor; procesador alternativo opcional, registrando cuál se usó.

| Tarea | Clave de idempotencia |
| --- | --- |
| Recepción | Canal + conversación + identificador del mensaje |
| Conservación | Huella + cuenta de destino |
| Extracción e interpretación | Huella + procesador + versión + configuración |
| Organización | Versión del elemento + versión del clasificador |
| Indexación | Fragmento + versión del método de indexación |

Una tarea Hecha con la misma clave no se vuelve a ejecutar; se reutiliza su resultado.

## 6. Procesadores por formato

| Formato | Extracción convencional (sin IA) | Lo que necesita IA | Salida |
| --- | --- | --- | --- |
| Texto del mensaje | El texto | Solo E3 y E7 | Elemento de tipo texto |
| Foto o imagen | Metadatos (fecha de captura, dimensiones); OCR si hay texto visible | Descripción (E6) | OCR + descripción |
| Captura de pantalla | OCR | Descripción breve solo si el OCR no basta | Igual que imagen |
| PDF con texto | Texto por página, títulos, tablas | Solo E7 | Texto por páginas |
| PDF escaneado | OCR por página | OCR con IA solo si la calidad es baja | Texto por página |
| Word y similares | Texto, títulos, tablas, imágenes incrustadas, metadatos | Descripción de imágenes solo si aportan | Texto estructurado |
| Excel, CSV | Hojas, encabezados, tipos y valores, conservando la estructura | Ninguna para extraer | Tabla estructurada + texto indexable |
| Presentación | Texto y notas por diapositiva | Descripción de imágenes solo si aportan | Texto por diapositiva |
| Nota de voz o audio | Duración y formato | Transcripción con marcas de tiempo, verificada antes de descartar el audio | Transcripción como original |
| ZIP | Lista y extracción; cada archivo como elemento propio | La de cada archivo interno | Elementos *contenido en* el ZIP |
| Video | — | — | No se incorpora (AC-13); se avisa |
| Otro formato | Huella, tamaño, tipo | — | Conservado; tarea no soportada |

Casos particulares: archivo con contraseña (se conserva y espera al usuario; la contraseña se usa una vez y no se guarda); archivo dañado (se conserva, tarea Fallida, aviso); archivo mayor que el límite del canal (aviso inmediato, se resuelve en C07); fecha de captura de la foto como fuente de fecha con menor autoridad que el usuario; elementos con restricción de procesamiento saltan la IA externa.

## 7. Eficiencia y costo de IA

1. Sin IA en recepción, conservación, creación de elementos, extracción convencional y entrega.
2. Nunca dos veces lo mismo: la clave de idempotencia evita reprocesar.
3. Una llamada por elemento para entender: descripción y propuesta de organización juntas cuando sea posible.
4. Lotes por contexto: los elementos de un mismo mensaje o contexto se organizan juntos.
5. Lo mínimo para organizar: extracción resumida y lista compacta de dimensiones y entidades, nunca el espacio completo.
6. El modelo más pequeño que alcance; los grandes quedan para generar resultados (C06). Se decide con pruebas en C10.
7. Costo registrado por tarea, sumado por día y mes; presupuesto y alertas en C09.

Reprocesar no es automático (4.3). La transcripción de audio no se puede rehacer.

## 8. Confirmaciones al usuario

| Momento | Cuándo | Contenido |
| --- | --- | --- |
| Recibido | Al terminar E2, en segundos | Marca breve: lo enviado está conservado |
| Organizado | Al cerrarse el contexto de conversación (AC-14) y terminar E7 | Aviso de cómo quedó organizado (AC-09) y preguntas agrupadas |

Los fallos se avisan de inmediato. Si el procesamiento se demora, el segundo aviso dice qué quedó conservado y que el análisis se completará después. Las consultas no generan estos avisos.

## 9. Fallos y recuperación

Ningún fallo hace perder un original ya recibido (CA-04). El único riesgo está antes de E1: servicio caído más tiempo del que el canal retiene mensajes (C09).

| Fallo | Recuperación |
| --- | --- |
| Mensaje entregado dos veces | Se ignora el duplicado por su clave |
| Servicio cae a mitad de una tarea | Vuelve a Pendiente al vencer el tiempo límite y se repite sin duplicar (CA-05) |
| Falla la descarga desde el canal | Reintentos; si se agotan, aviso para reenviar |
| Cuenta del grupo sin respuesta o llena | Se escribe en otra; alerta si el grupo se acerca a su límite |
| Solo una copia lograda | La segunda sigue en cola; el temporal no se libera hasta tener dos |
| Proveedor de IA caído o sin cupo | Reintentos con espera creciente y procesador alternativo |
| Temporal lleno | Alerta; se liberan primero los ya confirmados en dos copias |
| Propuesta errónea del clasificador | El usuario corrige con un mensaje; se registra |
| Datos estructurados dañados | Se restaura la última instantánea y se reaplican los eventos; las tareas se rehacen por idempotencia |

## 10. Decisiones

| Id | Decisión | Base |
| --- | --- | --- |
| DI-01 | Nueve etapas fijas; E1 a E4 garantizan conservación y recuperabilidad antes de cualquier análisis. | 3.1.3 |
| DI-02 | Cada etapa de E2 a E8 es una tarea con estado, tiempo límite, dependencias y clave de idempotencia. | 13.5, 13.6 |
| DI-03 | Tres colas persistentes: recepción, procesamiento y sincronización. | 13.5 |
| DI-04 | Reintentos con espera creciente para causas temporales; procesador alternativo opcional. | 5.2, 15.5 |
| DI-05 | Extracción convencional primero; IA solo para lo que no se obtiene de otra forma. | 4.3, 7.2 |
| DI-06 | Siete reglas de eficiencia de IA y costo registrado por tarea. | Sección 7 |
| DI-07 | El temporal se libera solo con dos copias verificadas o, en audio, con la transcripción verificada. | C02, AC-12 |
| DI-08 | Dos avisos por envío: "recibido" y "organizado"; fallos de inmediato. | Acordado 04-dic-2026 |
