# Sistema genérico de gestión y aprovechamiento de información
## Documento maestro de visión, alcance, requisitos y criterios de arquitectura

| Propiedad | Valor |
|---|---|
| Identificador | SGI-BASE-001 |
| Versión | 1.0 — Planeación completa (06-dic-2026) |
| Estado | Definición conceptual y requisitos preliminares |
| Tipo de documento | Documento base para análisis, planificación y diseño de software |
| Stack tecnológico | Seleccionado en C10 |
| Alcance inicial | Un usuario y un espacio de información |
| Evolución prevista | Múltiples usuarios, espacios privados y espacios compartidos |
| Enfoque | Modular, extensible, portable y económicamente sostenible |

---

# 0. Naturaleza y alcance de este documento

Este documento establece la base conceptual y funcional del proyecto. Su propósito es consolidar qué se quiere construir, qué problemas debe resolver, qué comportamientos se esperan, cuáles son las restricciones y qué aspectos deben investigarse antes de seleccionar una arquitectura tecnológica.

No constituye todavía un Software Design Document (SDD) definitivo ni una especificación técnica cerrada.

Se utilizará como referencia para desarrollar posteriormente:

- Especificación de requisitos de software (SRS).
- Modelo conceptual de información.
- Modelo de datos.
- Análisis de alternativas tecnológicas.
- Arquitectura de software.
- Diseño detallado de componentes.
- Estrategia de implementación.
- Plan de pruebas.
- Criterios de aceptación.

## 0.1. Clasificación de las decisiones

Para evitar que una hipótesis termine convirtiéndose accidentalmente en un requisito, se utilizarán las siguientes categorías:

**Acordado:** aspecto expresamente definido durante el planteamiento del proyecto.

**Requisito esperado:** comportamiento que el sistema debe ofrecer, aunque todavía falte especificar su implementación.

**Hipótesis de diseño:** propuesta que parece adecuada, pero requiere validación.

**Pendiente de definición:** aspecto que necesita información adicional o una decisión.

**Alternativa tecnológica:** herramienta o tecnología que se ha mencionado y que debe investigarse, sin implicar su adopción.

Las tecnologías incluidas en este documento no deben interpretarse como decisiones oficiales. La selección del stack se realizará posteriormente, mediante una comparación fundamentada.

## 0.2. Historial del documento

| Versión | Contenido |
|---|---|
| 0.1 | Documento base de visión, alcance y requisitos preliminares. |
| 0.2 | Ampliación detallada: escenarios, trazabilidad, contradicciones, recuperación, criterios de aceptación y revisión de Notion. |
| 0.3 | Fusión de 0.1 y 0.2. Se incorporan de 0.1 los principios de modularidad y sostenibilidad económica, los criterios generales de calidad y las observaciones por tecnología. Se registran las decisiones de la sección 0.3. |
| 0.4 | Se define la estructura documental (0.4) y se registran AC-08 a AC-11. |
| 0.5 | Se registran AC-12 a AC-14. AC-12 precisa la sección 4.1: del audio, el original es su transcripción exacta. Se responde 20.1 parcialmente. Se adopta un solo archivo por documento; las versiones se registran en esta tabla. Se cierra C01 y se define la ruta completa de capítulos (0.4). |
| 0.6 | Se registran AC-15 (depuración periódica) y AC-16 (almacenamiento en grupo de cuentas gratuitas). AC-15 precisa AC-04. Se cierra C02. |
| 0.7 | Se registran AC-17 (modelo de calidad) y AC-18 (piloto completamente funcional). Se cierra C03. Se cierra C04. Se registra AC-19 (mínima interrupción) y se cierra C05. Se cierra C06 (formatos: Word, PDF, Excel y ZIP). Se cierra C07 (servidor propio del canal; invitaciones; advertencia de costo de alojamiento para C09). Se registra AC-20 y se cierra C08. C09: orden de alojamiento Oracle, nube distribuida (Render + Neon) y PC; tope de IA USD 5 provisional; alternancia de proveedores de IA, incluidos chinos, solo con contenido no sensible. Inicia C10. |
| 0.8 | Se cierran C09 (operación), C10 (selección tecnológica: Python, PostgreSQL + pgvector, MEGA/Drive/Box, enrutador de IA, informes por dos caminos con acceso MCP de solo lectura) y C11 (pruebas y aceptación con SonarQube e ISO/IEC 25010). Termina la planeación por capítulos; sigue el SDD. |
| 0.9 | Se aprueba SGI-SDD-001 (diseño detallado, decisiones SD-01 a SD-10). Inician ADR y requisitos. |
| 1.0 | Se aprueban SGI-ADR (16 decisiones) y SGI-SRS-001 (50 funcionales, 44 no funcionales). Termina la planeación; sigue el plan de implementación. |
| 1.1 | Se registra AC-21 (datos personales en niveles gratuitos de IA) y se ajusta DS-10 en C08. |
| 1.2 | Se registra AC-22 (primero Render + Neon) y los ADR-017 y ADR-018. |
| 1.3 | Se registra AC-23 (archivos repetidos por espacio) y ADR-019. |
| 1.4 | Se registra AC-24 y ADR-023 (SGI-AMP-001: espacios privados a pedido y compartidos con política por espacio). Se actualizan SDD (§16), SRS (RQF-51 a RQF-61, RNF-45 a RNF-47; RQF-50 a P1) y PLAN. Los ADR pasan a archivos individuales en docs/adr, que reemplaza a SGI-ADR_registro-decisiones.md como único registro. |
| 1.5 | Se registran AC-25, ADR-024 y ADR-025 (SGI-AMP-002: asignación de nube por usuario, espacios de trabajo, registro con aprobación y autenticación en dos pasos). Se actualizan SRS (RQF-62 a RQF-69, RNF-48 a RNF-50) y AMP-001. |

## 0.3. Decisiones acordadas (03-dic-2026)

| Id | Decisión | Categoría | Secciones afectadas |
|---|---|---|---|
| AC-01 | Cada espacio de información inicia vacío. Lo único previo es una descripción breve del propósito del espacio, que sirve de contexto para interpretar lo que llegue. No hay categorías, colecciones ni entidades iniciales. | Acordado | 5.1, 20.3 |
| AC-02 | La clasificación es multidimensional y surge de la información. Un mismo elemento se relaciona a la vez con varias dimensiones (por ejemplo, fecha, actividad realizada, asignatura y tipo de actividad), y esas dimensiones se descubren a medida que llega información. | Acordado | 5.1, 5.4 |
| AC-03 | El grado de intervención del usuario no es un umbral fijo. Depende de qué se esté clasificando y del efecto de la decisión. | Acordado | 5.5, 20.3 |
| AC-04 | Los originales (fotos, documentos y demás archivos) no se eliminan durante el uso normal: ni el sistema ni una corrección los borran. Lo que cambia es su descripción, estado o vigencia, mediante marcas lógicas. Del audio, el original es su transcripción exacta (AC-12). La única forma de borrar originales es la depuración periódica decidida por el usuario (AC-15). | Acordado | 13.4, 14.5, 20.2 |
| AC-05 | Una modificación posterior de algo ya registrado (por ejemplo, la planeación de una actividad que cambia al mes siguiente) se representa como evolución: versión 1 histórica, versión 2 vigente, con trazabilidad de qué era y qué es ahora. No se resuelve eliminando ni sobrescribiendo. | Acordado | 6, 7 |
| AC-06 | La propuesta de Notion (Sistema RAG docente) queda desestimada como referencia de diseño. Obsidian, Markdown como formato central y la bóveda local quedan descartados como premisas. | Acordado | 18, 19 |
| AC-07 | Ningún documento de planeación se acopla a tecnologías concretas hasta la fase de selección tecnológica (21.5). | Acordado | Todo el documento |
| AC-08 | Estructura documental: este documento maestro concentra visión, requisitos, decisiones y versiones; cada tema se detalla en un capítulo. Cuando todos los capítulos estén cerrados se consolida un único SDD, y de él salen los ADR y los requisitos funcionales y no funcionales (ver 0.4). | Acordado (04-dic-2026) | 0.4, 21.6 |
| AC-09 | La intervención del usuario tiene dos formas: **pregunta** (la decisión espera respuesta) y **aviso** (el sistema decide y lo informa en una línea dentro de la confirmación de recepción, sin llamadas adicionales a la IA ni capa de retroalimentación; el usuario corrige con un mensaje normal). | Acordado (04-dic-2026) | 5.5 |
| AC-10 | Las contradicciones se buscan en un punto medio de costo: al incorporar, solo entre elementos que comparten entidad o acontecimiento, y solo sobre datos sensibles a la vigencia (fechas, plazos, decisiones, estados, valores); también al llegar una nueva versión y antes de generar un resultado. Riesgo aceptado: contradicciones entre elementos sin entidades comunes pueden detectarse tarde. | Acordado (04-dic-2026) | 7, 20.4 |
| AC-11 | Autoridad de las fuentes, de mayor a menor: (1) confirmación o corrección del usuario; (2) originales subidos (documentos, fotos y demás archivos); (3) notas y mensajes; (4) interpretaciones del sistema (descripciones, lecturas y conciliaciones hechas por IA). Si un documento dice una fecha y el usuario confirma otra, prevalece la del usuario; si no dice nada o confirma la del documento, queda la del documento. | Acordado (04-dic-2026) | 7.4, 20.4 |
| AC-12 | Del audio, lo que se conserva como original es su transcripción exacta: contiene la misma información que el audio con mucho menos peso. El archivo de audio se guarda solo hasta que la transcripción termina sin error y cubre toda la duración; entonces se descarta. Si la transcripción falla, el audio se conserva y se reintenta. Se registran la huella, la duración y el formato del audio. Diferencia con las imágenes: de una imagen se hace una interpretación, que no la reemplaza, y la imagen original se conserva siempre (AC-04). | Acordado (04-dic-2026) | 3.1.1, 4.1, AC-04 |
| AC-13 | El video queda fuera de alcance: interpretar su contenido no se justifica. Si llega un video, no se incorpora y la confirmación lo indica. | Acordado (04-dic-2026) | 3.1.1, 20.1 |
| AC-14 | Los mensajes recibidos se agrupan en un contexto de conversación, que se cierra tras unos minutos sin actividad (parámetro configurable, a calibrar en el piloto) o cuando empieza claramente otro tema. Una referencia ambigua ("esto", "lo anterior") genera una pregunta. | Acordado (04-dic-2026) | 3.1.5 |
| AC-15 | Depuración periódica: cuando el usuario lo decide (por ejemplo, al final del año), el sistema le presenta los originales del periodo y el usuario elige qué conservar en la nube, qué descargar a su PC o a un disco y qué borrar. Lo que se borra se elimina por completo de todas las copias para liberar espacio; no se archiva. Requiere confirmación explícita y nunca la inicia el sistema. Por defecto se conservan el texto y la organización (descripciones, relaciones, historial), que pesan muy poco, y el elemento queda marcado como depurado; el usuario puede pedir borrarlos también para empezar desde cero. | Acordado (04-dic-2026) | 13.4, 14.5, 20.2, AC-04 |
| AC-16 | Almacenamiento de originales en la nube, en una sola ubicación lógica formada por un grupo de 3 o 4 cuentas gratuitas dedicadas, de uno o varios proveedores, gestionado por el propio sistema. Cada original queda en dos cuentas distintas, de proveedores distintos cuando sea posible. Sin PC ni disco como parte del diseño. Si se acerca el límite o hay señales de bloqueo, se migra a almacenamiento de objetos de bajo costo. | Acordado (04-dic-2026) | 13, 21.2 |
| AC-17 | La calidad se evalúa con el modelo ISO/IEC 25010 para el producto y con un umbral de calidad de código en un analizador estático (SonarQube como referencia). Las métricas definidas en los capítulos (por ejemplo, las de recuperación de C03) son obligatorias, no aspiracionales. El detalle va en C11. | Acordado (04-dic-2026) | 9 (v0.1), 15.3, 17 |
| AC-18 | El piloto debe ser completamente funcional: cubre el ciclo completo de la sección 16 (fase 3) y solo se acepta si cumple todas las métricas obligatorias. | Acordado (04-dic-2026) | 16, 17 |
| AC-19 | Mínima interrupción: el sistema organiza por su cuenta para que el usuario no tenga que estar pendiente. Pregunta solo ante un bloqueo real o algo que no cuadra, y en esos casos prefiere preguntar antes que inventar. Tope: en promedio, no más de una pregunta por envío. | Acordado (04-dic-2026) | 5.5, 7.5 |
| AC-20 | Modelos de IA escalonados: modelos pequeños y baratos para tareas simples y modelos de mejor razonamiento para tareas complejas. Propuesta del usuario: Gemini para organizar y leer fotos y documentos (preferiblemente en nivel gratuito) y, para informes, el modelo que el usuario elija (posiblemente Claude); selección final en C10. El sistema es genérico: las fotos son de actividades, no retratos. Por defecto todo puede ir a niveles gratuitos; lo que el usuario marque como sensible solo va a niveles de pago cuyos términos excluyan revisar o usar los datos. No se usan varias cuentas o proyectos para sumar cupos gratuitos de un mismo proveedor; sí se puede alternar entre proveedores distintos. | Acordado (04-dic-2026) | 5.2, 7.2, 14.6 |
| AC-21 | Datos personales en niveles gratuitos de IA: lo ideal es que no se envíe ninguno; para el piloto se aprueba lo definido en AC-20 y, de ahí en adelante, marcar lo sensible es responsabilidad del usuario. Ajusta DS-10 (C08). | Acordado (06-dic-2026) | 14.6 |
| AC-22 | Alojamiento: primero Render + Neon; se pasa a Oracle si hace falta. Ajusta el orden de DO-02 (C09). Su configuración se hace aparte. | Acordado (06-dic-2026) | 18.12 |
| AC-23 | Un archivo repetido se reconoce solo dentro de su espacio; entre espacios se guarda aparte. Ajusta el caso 14 de C01. | Acordado (07-dic-2026) | 10.5 |
| AC-24 | Espacios y políticas: cada usuario puede tener como máximo un espacio privado, que se crea solo si lo pide y el administrador del sistema lo aprueba; quien entra invitado a un espacio compartido solo accede a ese espacio y puede subir archivos en él. El administrador de un compartido puede invitar dentro del máximo de miembros. El administrador del sistema fija por espacio cuota (5 GB por defecto), copias 1 o 2, tipos de archivo, tamaño máximo (50 MB), parte del tope de IA, sensible y máximo de miembros (5). Uso actual: hasta 3 personas, con miras a ofrecerse como servicio. Detalle en SGI-AMP-001. | Acordado (11-dic-2026) | 10, 13, 14 |
| AC-25 | Espacios de trabajo: la administración da a cada usuario una asignación de nube (5 GB por defecto) y límites (2 espacios, 3 personas por compartido); el usuario la reparte en espacios aislados de tamaño fijo, privados o compartidos, y administra los suyos. Personas nuevas por invitación de la administración o por solicitud aprobada. Código de app autenticadora obligatorio para el modo Control; PIN o app opcional para usuarios. Reemplaza en parte AC-24. Detalle en SGI-AMP-002. | Acordado (11-dic-2026) | 10, 13, 14 |

## 0.4. Estructura documental

La planeación cubre todo el sistema mediante once capítulos. Cada sección del documento maestro queda asignada a al menos un capítulo, para que ningún requisito quede sin diseño.

| Documento | Contenido | Secciones del maestro | Estado |
|---|---|---|---|
| SGI-BASE-001 (este documento) | Visión, requisitos, restricciones, decisiones acordadas y versiones. | Todas | Vigente, se actualiza |
| C01 Modelo de información | Conceptos, relaciones, versiones, procedencia, contradicciones y casos límite. | 4.2, 5, 6, 7, 21.1 | Cerrado (04-dic-2026) |
| C02 Almacenamiento, respaldo y sincronización | Volumen estimado, escenarios local, nube, NAS e híbrido, costos, redundancia, respaldo, depuración y restauración. | 12.3, 12.4, 13, 21.2 | Cerrado (04-dic-2026) |
| C03 Recuperación | Búsqueda exacta, estructurada, textual, semántica, temporal y relacional; recuperación de originales y conjuntos; selección de contexto para IA. | 8, 21.3 | Cerrado (04-dic-2026) |
| C04 Ingesta y procesamiento | Flujo de recepción, intención, conservación, colas, tareas, reintentos y procesadores por formato. | 3, 4, 13.5, 13.6 | Cerrado (04-dic-2026) |
| C05 Organización y clasificación | Funcionamiento del clasificador, uso del contexto del espacio, preguntas y avisos, detección de contradicciones. | 5, 7, 20.3, 20.4 | Cerrado (04-dic-2026) |
| C06 Generación y exportación | Tipos de resultado, plantillas, uso de evidencias, citas, paquetes y verificación del resultado. | 9, 20.5 | Cerrado (04-dic-2026) |
| C07 Interfaz y canal | Canal de comunicación, límites de archivos, interacción con preguntas, avisos y entregas. | 11 | Cerrado (04-dic-2026) |
| C08 Seguridad, privacidad y espacios | Autenticación, permisos, aislamiento de espacios, secretos, datos enviados a modelos externos. | 10, 14 | Cerrado (04-dic-2026) |
| C09 Operación | Despliegue, disponibilidad, observabilidad, costos de operación y recuperación ante fallos. | 13.8, 15, 20.6 | Cerrado (06-dic-2026); P-01 (registro en Oracle) queda para la implementación |
| C10 Selección tecnológica | Comparación fundamentada de alternativas por responsabilidad. | 18, 21.5 | Cerrado (06-dic-2026) |
| C11 Pruebas y aceptación | Casos de prueba y resultados verificables para cada criterio de aceptación. | 9 (calidad), 17 | Cerrado (06-dic-2026): SonarQube alineado con ISO/IEC 25010, 25023 y 25040; piloto de 4 semanas |
| SDD | Consolidación detallada de todos los capítulos cerrados. | 21.6 | Aprobado (06-dic-2026): docs/SGI-SDD-001_diseno-detallado.md |
| ADR, requisitos funcionales y no funcionales | Derivados del SDD. | — | Aprobados (06-dic-2026): docs/adr/ (un archivo por ADR), SGI-SRS-001_requisitos.md |

Los capítulos C01 a C09 son independientes de la tecnología (AC-07); C10 elige tecnologías contra los requisitos que fijen los capítulos anteriores. C11 se construye en paralelo a medida que cada capítulo define comportamientos verificables.

Mientras un capítulo está en elaboración se trabaja como documento vivo; al cerrarse se guarda en `docs/capitulos/`. Cada documento es un solo archivo que se actualiza; no se guardan copias por versión. Los cambios quedan registrados en la tabla 0.2 de historial.

---

# 1. Visión general del proyecto

## 1.1. Propósito

Desarrollar un sistema genérico capaz de recibir, comprender, organizar, almacenar, relacionar, recuperar y aprovechar información heterogénea, permitiendo convertirla en productos útiles mediante solicitudes del usuario.

El sistema debe funcionar como una infraestructura personal de gestión de información que reduzca el trabajo manual de clasificación, búsqueda, lectura, comparación, consolidación y elaboración de documentos.

La finalidad no es almacenar indiscriminadamente cualquier dato ni convertirse en un chat que responda utilizando archivos. Su propósito es conservar información relevante, comprender su contexto y facilitar su reutilización en diferentes momentos y para diferentes necesidades.

El sistema debe poder trabajar con información acumulada durante meses o años y permitir que el usuario la aproveche sin tener que recordar dónde está cada archivo o cómo estaba organizado.

## 1.2. Problema que busca resolver

Actualmente, la información de una persona o proyecto puede encontrarse dispersa en:

- Conversaciones.
- Mensajes.
- Notas de texto.
- Grabaciones.
- Fotografías.
- Capturas de pantalla.
- Documentos.
- Carpetas.
- Hojas de cálculo.
- Presentaciones.
- Archivos comprimidos.
- Diferentes dispositivos y servicios de almacenamiento.

La dificultad no consiste únicamente en conservar estos elementos. También existe un problema de comprensión y reutilización.

Para producir un documento o resolver una consulta, normalmente es necesario:

1. Recordar dónde se encuentra la información.
2. Buscar manualmente entre archivos.
3. Identificar cuáles son relevantes.
4. Abrir y revisar diferentes documentos.
5. Relacionar información que aparece en fuentes distintas.
6. Identificar qué información está vigente.
7. Reconocer cambios y versiones.
8. Seleccionar evidencias.
9. Organizar el contenido.
10. Elaborar el producto final.

El sistema debe automatizar buena parte de ese proceso, manteniendo la posibilidad de intervención humana cuando exista incertidumbre.

## 1.3. Objetivo general

Construir una solución modular y extensible que permita incorporar información heterogénea, conservar sus fuentes originales, extraer y organizar su contenido, establecer relaciones y trazabilidad, recuperar elementos de manera precisa y generar productos documentales o conjuntos de archivos bajo demanda.

## 1.4. Objetivos específicos

1. Proporcionar un mecanismo sencillo para incorporar información desde diferentes formatos.
2. Conservar los archivos originales y registrar su procedencia.
3. Extraer información útil mediante procesamiento especializado.
4. Organizar los elementos utilizando metadatos, entidades, relaciones y contexto.
5. Permitir clasificación automática y clasificación asistida por el usuario.
6. Facilitar búsquedas exactas, estructuradas, textuales y semánticas.
7. Recuperar archivos originales, no solamente fragmentos de texto.
8. Relacionar documentos y evidencias con sus respectivos contextos.
9. Mantener versiones y reconstruir la evolución de la información.
10. Detectar posibles contradicciones y preservar las diferentes fuentes.
11. Generar productos adaptados a solicitudes e instrucciones.
12. Exportar documentos y colecciones de archivos.
13. Minimizar costos de almacenamiento, procesamiento y operación.
14. Permitir cambiar proveedores de IA y almacenamiento.
15. Facilitar una futura ampliación a múltiples usuarios y espacios.

## 1.5. Principios rectores

### Generalidad

El sistema no debe estar especializado en docencia, educación, gestión empresarial, investigación, administración de proyectos ni ningún otro dominio particular.

Debe poder adaptarse a diferentes actividades y conjuntos de información.

### Independencia tecnológica

La lógica principal no debe depender de un modelo, proveedor de IA, plataforma de almacenamiento o interfaz específica.

### Preservación

La información original debe conservarse como fuente de referencia. Los resultados de procesamiento y generación son derivados, no sustitutos.

### Organización contextual

La clasificación debe basarse en el significado y las relaciones de la información, no exclusivamente en nombres de carpetas o etiquetas.

### Recuperación verificable

Los resultados deben poder vincularse con sus fuentes. Cuando se solicite un archivo, el sistema debe poder localizar y entregar el original correspondiente.

### Trazabilidad histórica

Los cambios no deben borrar automáticamente el pasado. El sistema debe permitir reconstruir cómo evolucionó la información.

### Eficiencia

No debe procesarse repetidamente contenido que ya fue procesado ni enviarse innecesariamente grandes cantidades de información a los modelos.

### Portabilidad

Los archivos y datos deben poder exportarse, respaldarse y trasladarse.

### Modularidad

Cada responsabilidad debe poder evolucionar o reemplazarse sin reconstruir todo el sistema.

### Sostenibilidad económica

Se deben minimizar los costos recurrentes, el consumo de IA y la dependencia de cuotas limitadas.

### Simplicidad proporcional

La arquitectura debe ser suficientemente sólida para evolucionar, pero no debe introducir complejidad distribuida o empresarial sin una necesidad real.

---

# 2. Modelo conceptual de utilización

## 2.1. Dos grandes momentos de funcionamiento

El sistema debe funcionar alrededor de dos actividades principales.

**A. Incorporación y conservación de información**

El usuario envía información y el sistema se encarga de recibirla, conservarla, comprenderla y organizarla.

**B. Aprovechamiento de información**

El usuario solicita algo y el sistema identifica, recupera y utiliza la información existente para entregar el resultado.

Estas actividades deben ser independientes.

El usuario no debería tener que solicitar un informe cada vez que incorpora un documento, ni el sistema debería ejecutar análisis complejos constantemente.

## 2.2. Ejemplos ilustrativos de utilización

Los siguientes escenarios sirven para comprobar que la solución es genérica. No constituyen dominios exclusivos del proyecto.

### Escenario A: acumulación de información de una actividad

Una persona incorpora diariamente mensajes, fotografías, documentos y grabaciones relacionadas con una actividad.

El sistema:

- Recibe los elementos.
- Conserva los originales.
- Identifica fechas y contexto.
- Extrae información relevante.
- Relaciona los elementos.
- Organiza las evidencias.

Posteriormente, el usuario solicita un informe de un periodo determinado.

El sistema debe recuperar las fuentes correspondientes, identificar los objetivos y acontecimientos relevantes, organizar la información y generar el documento.

Si se solicitan imágenes, debe poder incorporarlas y relacionarlas con sus fuentes.

### Escenario B: consolidación de documentación

Una persona incorpora documentos, guías, apuntes, ejercicios y material de diferentes temas.

Posteriormente solicita consolidar la información relacionada con un tema.

El sistema debe:

- Identificar los documentos pertinentes.
- Evitar incorporar fuentes irrelevantes.
- Relacionar conceptos que aparecen en distintos archivos.
- Identificar posibles inconsistencias.
- Elaborar un compendio.
- Entregar las fuentes originales si se solicitan.

### Escenario C: evolución de una propuesta

Una persona registra una propuesta inicial y posteriormente incorpora correcciones, nuevas decisiones y documentos actualizados.

El sistema debe conservar la evolución.

Cuando el usuario solicite una reconstrucción histórica, deberá poder explicar:

- Qué se había propuesto inicialmente.
- Qué modificaciones se realizaron.
- Qué información justificó los cambios.
- Cuál es el estado posterior.
- Qué elementos fueron descartados o sustituidos.
- Qué decisiones siguen vigentes.

### Escenario D: recuperación exacta de archivos

El usuario solicita:

> Encuentra las fotografías originales relacionadas con la actividad de determinado día.

El sistema debe localizar los archivos, verificar su correspondencia con los criterios y entregar las imágenes originales.

No debe limitarse a describirlas o resumirlas.

### Escenario E: generación y recuperación combinadas

El usuario solicita un informe que incluya evidencias y también los documentos que respaldan su contenido.

El sistema debe producir el informe, localizar las fuentes utilizadas y preparar una exportación con los elementos solicitados.

---

# 3. Alcance funcional detallado

## 3.1. Captura e incorporación de información

### 3.1.1. Tipos de entrada

El sistema debe contemplar la recepción de:

| Tipo | Ejemplos |
|---|---|
| Texto | Mensajes, anotaciones, descripciones e instrucciones. |
| Imágenes | Fotografías, capturas, escaneos y evidencias. |
| Audio | Notas de voz, grabaciones y conversaciones. Se conserva su transcripción, no el archivo (AC-12). |
| Documentos | PDF, DOCX y formatos equivalentes. |
| Hojas de cálculo | XLSX, CSV y otros datos tabulares. |
| Presentaciones | PPTX y formatos similares. |
| Archivos comprimidos | ZIP y otros contenedores. |
| Otros formatos | Archivos que puedan incorporarse mediante extensiones futuras. |

El soporte efectivo dependerá de los procesadores implementados. La arquitectura no debe asumir que todos los formatos estarán disponibles en el primer piloto.

### 3.1.2. Identificación de la recepción

Cada elemento incorporado debe generar un registro de recepción.

Se deberá contemplar:

- Identificador interno.
- Fecha y hora de recepción.
- Usuario que lo envió.
- Canal de entrada.
- Espacio de información de destino.
- Tipo de contenido.
- Identificador del mensaje de origen, cuando exista.
- Estado de recepción.
- Estado de almacenamiento.
- Estado de procesamiento.

El registro permitirá diferenciar un mensaje recibido de un archivo efectivamente conservado.

### 3.1.3. Conservación previa al procesamiento

La recepción y el procesamiento deben estar separados.

El sistema no debe depender de que un modelo de IA termine correctamente para conservar el archivo original.

Flujo esperado:

1. Recibir el elemento.
2. Registrar la recepción.
3. Obtener el archivo cuando corresponda.
4. Validar que la descarga terminó correctamente.
5. Guardar el original.
6. Verificar su integridad.
7. Registrar su ubicación.
8. Marcarlo como conservado.
9. Iniciar los procesos de extracción y organización.

Si la IA no está disponible, el original debe permanecer almacenado y el procesamiento debe poder reanudarse.

### 3.1.4. Duplicados

El sistema debe contemplar que un mismo archivo pueda enviarse más de una vez.

Se deberá investigar el uso de identificadores de contenido, como hashes criptográficos, para detectar archivos idénticos.

Hay que distinguir:

- Archivo binariamente idéntico.
- Archivo con nombre diferente, pero contenido idéntico.
- Documento modificado.
- Copia de un documento con diferencias menores.
- Dos documentos diferentes que describen el mismo acontecimiento.

No todos estos casos deben tratarse como duplicados.

La detección de duplicados no debe provocar la eliminación automática de información sin una política definida.

### 3.1.5. Recepción de información sin contexto

Cuando el usuario envíe un elemento sin explicar a qué pertenece, el sistema debe intentar inferir su contexto utilizando:

- El contenido.
- La fecha.
- El remitente.
- La conversación.
- Las entidades identificadas.
- Los elementos existentes.
- Las relaciones anteriores.

Si la confianza es insuficiente, deberá solicitar aclaración.

---

# 4. Procesamiento y comprensión del contenido

## 4.1. Procesamiento por tipo de contenido

Cada formato requiere capacidades diferentes.

### Audio

Se deberá contemplar:

- Transcripción.
- Identificación de idioma cuando corresponda.
- Marcas temporales, si el procesador las ofrece.
- Segmentación del contenido.
- Identificación de temas y entidades.
- Vinculación de la transcripción con el archivo original.

La transcripción exacta y verificada es el original del audio; el archivo de audio se descarta después de verificarla (AC-12). Esto no aplica a imágenes: su descripción es una interpretación y nunca reemplaza la imagen.

### Imágenes

Se deberá contemplar:

- Descripción visual.
- Identificación de elementos relevantes.
- Extracción de texto mediante OCR.
- Reconocimiento de fechas o información visible cuando sea posible.
- Relación con actividades, documentos o acontecimientos.
- Conservación del archivo original.

Una descripción generada no debe presentarse como una transcripción exacta de todo lo que aparece en la imagen.

### Documentos

Se deberá contemplar:

- Extracción de texto.
- Identificación de títulos y secciones.
- Conservación de la estructura cuando sea posible.
- Extracción de tablas.
- Identificación de metadatos.
- Relación entre fragmentos y páginas.
- Conservación de la referencia al documento original.

En archivos escaneados será necesario utilizar OCR cuando no exista texto extraíble.

### Información tabular

Se deberá evaluar la extracción de:

- Hojas.
- Columnas.
- Filas.
- Tipos de datos.
- Relaciones.
- Valores.
- Estructuras.

No se debe convertir automáticamente una hoja de cálculo compleja en texto plano si ello implica perder información estructural.

## 4.2. Contenido original y contenido derivado

Se propone distinguir conceptualmente los siguientes objetos:

| Objeto | Función |
|---|---|
| Original | Archivo o contenido recibido inicialmente. |
| Extracción | Texto o datos obtenidos del original. |
| Interpretación | Descripción o análisis generado. |
| Metadatos | Información descriptiva y administrativa. |
| Índice | Estructura utilizada para localizar el contenido. |
| Relación | Asociación con otros elementos. |
| Resultado | Documento o producto generado a partir de la información. |

Cada derivado debe conservar una referencia al elemento del que proviene.

Si cambia el procesador o se mejora un modelo, se podrá generar una nueva extracción o interpretación sin perder el resultado anterior ni el original.

## 4.3. Procesamiento incremental

El sistema debe evitar procesar nuevamente un archivo sin necesidad.

Se deberá considerar:

- Identidad del archivo.
- Versión del procesador.
- Configuración utilizada.
- Fecha de procesamiento.
- Resultado obtenido.
- Estado del proceso.
- Errores registrados.

Si cambia el modelo de transcripción, por ejemplo, se podrá decidir si conviene reprocesar determinados audios.

La actualización de un modelo no debe provocar automáticamente el reprocesamiento de todos los archivos almacenados.

---

# 5. Organización del conocimiento

## 5.1. Organización adaptable

El sistema debe poder representar diferentes estructuras de información.

No se debe imponer una clasificación fija como:

- Trabajo.
- Estudios.
- Personal.
- Proyectos.

Estas categorías pueden ser útiles en determinados casos, pero no necesariamente representan todos los escenarios.

La organización deberá surgir de la información existente y de las necesidades de cada espacio.

Cada espacio inicia vacío (AC-01). La única información previa es una descripción breve de su propósito.

La clasificación es multidimensional (AC-02). Ejemplo ilustrativo, sin que el sistema quede acoplado a este dominio: un docente envía "12 de julio de 2026: se hizo X actividad en la clase de castellano" junto con una fotografía de la actividad y el PDF del taller. El sistema no solo asocia los archivos a una fecha: también los relaciona con la actividad realizada, la asignatura y el tipo de actividad. Si "castellano" o "taller" no existían todavía en el espacio, aparecen en ese momento como nuevos valores de organización.

## 5.2. Metadatos

Cada elemento podrá disponer de metadatos según su naturaleza.

Entre los posibles metadatos:

- Identificador.
- Nombre.
- Tipo de archivo.
- Formato.
- Tamaño.
- Fecha de incorporación.
- Fecha de creación del contenido.
- Fecha del acontecimiento relacionado.
- Fuente.
- Usuario de origen.
- Espacio.
- Tema.
- Entidades.
- Categorías.
- Etiquetas.
- Relaciones.
- Estado.
- Versión.
- Ubicación.
- Hash de integridad.

No todos los campos deben ser obligatorios.

Se debe distinguir la fecha de recepción de la fecha del acontecimiento descrito. Una fotografía recibida hoy podría corresponder a una actividad de hace tres meses.

## 5.3. Entidades

El sistema podrá identificar entidades que aparecen repetidamente.

Ejemplos:

- Personas.
- Organizaciones.
- Lugares.
- Proyectos.
- Actividades.
- Productos.
- Conceptos.
- Eventos.
- Documentos.

Las entidades deben permitir agrupar información que se encuentra distribuida en diferentes archivos.

La identificación de entidades no debe asumir que dos nombres similares corresponden siempre a la misma persona, organización o concepto.

Cuando exista ambigüedad, se debe conservar la incertidumbre o solicitar confirmación.

## 5.4. Relaciones

Se deben contemplar diferentes tipos de relación:

- Pertenece a.
- Hace referencia a.
- Es evidencia de.
- Es una versión de.
- Sustituye a.
- Corrige a.
- Amplía a.
- Contradice a.
- Se deriva de.
- Está relacionado con.
- Ocurrió durante.
- Fue producido por.

Las relaciones deben tener un significado explícito y no limitarse a enlaces sin contexto.

## 5.5. Organización automática y asistida

El sistema puede clasificar automáticamente cuando exista suficiente evidencia.

Cuando no pueda determinar una clasificación razonable, deberá preguntar.

Las aclaraciones deben registrarse cuando sean relevantes, para evitar repetir preguntas que ya fueron resueltas.

También se deberá contemplar que el usuario pueda corregir una clasificación anterior.

Una corrección de clasificación no debe modificar el contenido original.

La necesidad de preguntar depende de qué se clasifica y del efecto de la decisión, no de un umbral único (AC-03).

---

# 6. Modelo de información y trazabilidad

Esta sección es especialmente importante para el proyecto y debe desarrollarse como una de las bases del futuro modelo de datos.

## 6.1. Diferenciar archivo, información y afirmación

No todo lo que contiene un archivo debe tratarse como una única unidad de conocimiento.

Se deben distinguir al menos tres niveles:

**Archivo:** elemento físico o digital conservado.

**Contenido informativo:** información extraída o identificada dentro del archivo.

**Afirmación o hecho registrado:** proposición concreta que el sistema puede relacionar con una fuente, fecha y contexto.

Ejemplo:

Un documento puede contener la afirmación de que una propuesta tenía determinado alcance.

Posteriormente otro documento puede indicar que el alcance cambió.

El sistema debe poder conservar ambas afirmaciones y relacionarlas con sus respectivas fuentes y fechas.

No debe modificar retrospectivamente el primer documento para que parezca que siempre contuvo la segunda afirmación.

## 6.2. Trazabilidad de origen

Cada información utilizada en una respuesta o producto debe poder relacionarse con su fuente cuando sea posible.

Se deberá registrar:

- Archivo de origen.
- Ubicación dentro del archivo.
- Página, sección o fragmento, cuando corresponda.
- Fecha de recepción.
- Fecha del contenido, si se conoce.
- Proceso de extracción.
- Modelo o herramienta utilizada.
- Versión del procesador.
- Transformaciones realizadas.
- Relaciones creadas.
- Confianza o incertidumbre, cuando sea relevante.

La finalidad es permitir responder:

- ¿De dónde salió esta información?
- ¿Qué archivo la contiene?
- ¿En qué parte del archivo aparece?
- ¿Fue extraída o interpretada por IA?
- ¿Qué otras fuentes respaldan la misma información?
- ¿Qué modificaciones tuvo?

## 6.3. Historial de modificaciones

Los elementos que admitan modificaciones deberán conservar un historial.

Se propone distinguir:

1. Creación inicial.
2. Modificación.
3. Corrección.
4. Ampliación.
5. Sustitución.
6. Anulación o retiro.
7. Restauración.

Cada operación relevante deberá registrar:

- Identificador del elemento.
- Versión anterior.
- Versión nueva.
- Fecha y hora.
- Autor o agente responsable.
- Motivo, cuando se conozca.
- Descripción del cambio.
- Fuente que justifica el cambio.
- Estado resultante.

Se debe evaluar si conviene utilizar versionamiento completo, registros de eventos, snapshots o una combinación.

No se ha seleccionado un mecanismo técnico.

## 6.4. Diferentes tipos de tiempo

La trazabilidad debe distinguir, cuando sea posible:

**Tiempo de registro:** cuándo el sistema recibió o registró la información.

**Tiempo de validez:** desde cuándo y hasta cuándo se considera válida una información.

**Tiempo de acontecimiento:** cuándo ocurrió el hecho descrito.

Estas fechas pueden ser diferentes.

Ejemplo:

- Una decisión se tomó en marzo.
- El documento se envió al sistema en abril.
- La decisión dejó de estar vigente en junio.

El sistema debería poder reconstruir qué se conocía y qué se consideraba vigente en cada periodo.

## 6.5. Reconstrucción histórica

Debe ser posible realizar consultas temporales.

Ejemplos:

- ¿Qué versión de la propuesta existía en marzo?
- ¿Qué objetivos estaban establecidos antes de una modificación?
- ¿Qué documentos respaldaban una decisión en determinado momento?
- ¿Qué cambió entre dos versiones?
- ¿Qué información fue retirada y por qué?
- ¿Qué decisiones fueron reemplazadas?

El resultado debe distinguir claramente el estado histórico del estado actual.

## 6.6. Trazabilidad de documentos generados

La generación de productos también debe dejar un registro.

Para un informe, por ejemplo, se debería poder identificar:

- Solicitud original.
- Fecha de generación.
- Plantilla utilizada.
- Instrucciones relevantes.
- Fuentes consultadas.
- Versiones de las fuentes.
- Archivos incorporados.
- Modelo utilizado, cuando corresponda.
- Procesamiento realizado.
- Resultado generado.
- Modificaciones posteriores.

Esto permitiría reconstruir cómo se produjo un documento y qué información se utilizó.

No se pretende registrar cada operación interna irrelevante de un modelo, sino conservar la procedencia y las decisiones que permitan auditar el resultado.

---

# 7. Contradicciones, incertidumbre y vigencia

La detección y gestión de contradicciones es una capacidad importante. No debe confundirse con seleccionar automáticamente la información más reciente.

## 7.1. Qué se considera contradicción

Puede existir una contradicción cuando dos fuentes presentan afirmaciones incompatibles sobre un mismo asunto, dentro de un contexto comparable.

Ejemplos:

- Dos documentos indican fechas diferentes para un mismo acontecimiento.
- Una fuente establece un valor y otra presenta un valor distinto.
- Una propuesta define una condición que posteriormente se modifica.
- Dos personas proporcionan versiones incompatibles de un hecho.
- Un documento declara vigente una decisión y otro indica que fue sustituida.

No todas las diferencias son contradicciones.

Una propuesta inicial y una propuesta posterior pueden representar una evolución válida.

Un dato diferente puede corresponder a otro periodo, contexto o entidad.

## 7.2. Clasificación de diferencias

El sistema deberá distinguir, al menos conceptualmente:

| Situación | Tratamiento esperado |
|---|---|
| Contradicción real | Conservar las afirmaciones y señalar incompatibilidad. |
| Cambio temporal | Registrar la evolución y determinar vigencia. |
| Corrección | Relacionar el dato corregido con el anterior. |
| Ampliación | Conservar la información anterior y agregar detalles. |
| Diferencia contextual | Mantener ambas informaciones con sus contextos. |
| Duplicación | Identificar posibles registros repetidos. |
| Incertidumbre | Mantener el dato como no confirmado. |
| Fuente insuficiente | Evitar presentar la información como un hecho establecido. |

## 7.3. Tratamiento de contradicciones

Cuando se identifique una posible contradicción, el sistema debería:

1. Identificar las afirmaciones relacionadas.
2. Localizar las fuentes originales.
3. Comparar fechas y contextos.
4. Determinar si se trata de información temporal o incompatible.
5. Registrar la relación correspondiente.
6. Conservar ambas fuentes.
7. Evitar eliminar o sobrescribir información.
8. Solicitar intervención humana si no puede resolver el caso.
9. Reflejar la incertidumbre en las respuestas y productos.

## 7.4. Vigencia de la información

El sistema debe diferenciar entre:

- Información vigente.
- Información histórica.
- Información sustituida.
- Información descartada.
- Información pendiente de validación.
- Información contradictoria.
- Información cuya vigencia se desconoce.

No se debe asumir que una fuente reciente siempre es más confiable.

La autoridad de una fuente puede depender de su naturaleza, contexto, autoría y relación con el asunto.

Por ejemplo, un documento oficial anterior puede tener mayor autoridad que un mensaje reciente no confirmado.

## 7.5. Intervención del usuario

Cuando la contradicción tenga consecuencias importantes y no pueda resolverse mediante reglas explícitas, el sistema podrá preguntar.

Ejemplo:

> Encontré dos fechas diferentes para el mismo acontecimiento. Una aparece en el documento original y otra en una actualización posterior. ¿La segunda reemplaza a la primera o ambas corresponden a acontecimientos distintos?

La respuesta debe quedar registrada como una resolución o aclaración, no simplemente utilizarse de manera temporal durante la conversación.

## 7.6. No inventar reconciliaciones

El sistema no debe:

- Elegir arbitrariamente una fuente.
- Eliminar la versión anterior.
- Presentar una inferencia como confirmación.
- Ocultar contradicciones relevantes.
- Confundir una modificación con un error.
- Afirmar que algo fue aprobado si no existe evidencia.

Cuando no exista suficiente información, debe comunicarlo.

---

# 8. Recuperación de información y archivos

## 8.1. Objetivo

Permitir que el usuario encuentre información concreta y recupere los elementos originales, sin depender de conocer su ubicación física o nombre de archivo.

## 8.2. Tipos de búsqueda

Se deberán evaluar:

**Búsqueda exacta:** por nombre, identificador, fecha, formato o valor.

**Búsqueda estructurada:** por metadatos, entidades, estados, categorías y relaciones.

**Búsqueda textual:** por palabras y contenido extraído.

**Búsqueda semántica:** por significado y similitud conceptual.

**Búsqueda temporal:** por intervalos de fechas, periodos y evolución.

**Búsqueda relacional:** por archivos vinculados con proyectos, actividades, personas o documentos.

**Búsqueda híbrida:** combinación de los mecanismos anteriores.

No se ha determinado qué tecnología implementará cada modalidad.

## 8.3. Recuperación de originales

La recuperación debe devolver el archivo original cuando sea solicitado.

El sistema debe diferenciar:

- Encontrar el contenido de un archivo.
- Encontrar una descripción generada.
- Encontrar el archivo original.
- Encontrar una versión específica.
- Encontrar un conjunto de archivos relacionados.

Si el usuario solicita una imagen, no debe recibir solamente su descripción textual.

## 8.4. Recuperación por contexto

El sistema debe poder interpretar solicitudes expresadas naturalmente.

Ejemplo:

> Encuentra las fotografías de la actividad de la segunda semana de mayo.

Para resolverlo puede necesitar identificar:

- El periodo.
- La actividad.
- El tipo de archivo.
- El espacio de información.
- Las relaciones existentes.

Si existen varias actividades posibles, debe solicitar aclaración.

## 8.5. Recuperación de conjuntos

El sistema debe permitir recuperar colecciones completas.

Ejemplos:

- Todos los documentos asociados con una actividad.
- Las imágenes utilizadas en un informe.
- Las versiones de una propuesta.
- Los archivos de un periodo.
- Los documentos que respaldan una decisión.

El resultado debe mantener identificadores y referencias para evitar perder la procedencia de cada elemento.

## 8.6. Selección de contexto para IA

El sistema no debe entregar todos los archivos al modelo.

Debe seleccionar la información pertinente según la solicitud.

Se deberá evaluar una estrategia que combine:

- Filtros estructurados.
- Índices textuales.
- Relaciones.
- Recuperación semántica.
- Relevancia.
- Fechas.
- Versiones.
- Fuentes autorizadas.

El agente debe poder solicitar documentos completos cuando sean necesarios, pero no leerlos indiscriminadamente.

---

# 9. Generación de productos y exportación

## 9.1. Flexibilidad

El sistema debe admitir productos diferentes según la solicitud.

No se debe limitar a una plantilla o tipo de documento.

La generación puede utilizar:

- Instrucciones directas.
- Plantillas proporcionadas.
- Estructuras definidas por el usuario.
- Reglas de formato.
- Fuentes seleccionadas.
- Evidencias.
- Versiones históricas.

## 9.2. Tipos de resultados

Se contemplan:

- Informes.
- Compendios.
- Resúmenes.
- Análisis.
- Rúbricas.
- Matrices.
- Guías.
- Documentos técnicos.
- Tablas.
- Datos estructurados.
- Presentaciones.
- Colecciones de imágenes.
- Conjuntos de documentos.
- Paquetes de archivos.

La lista no es exhaustiva.

## 9.3. Uso de evidencias

Cuando un producto requiera evidencias, el sistema deberá:

1. Identificar las afirmaciones que necesitan respaldo.
2. Buscar documentos y archivos relacionados.
3. Seleccionar evidencias pertinentes.
4. Verificar su correspondencia.
5. Incorporar las evidencias al producto cuando corresponda.
6. Mantener referencias a los originales.

No debe insertar imágenes únicamente porque estén relacionadas superficialmente con el tema.

## 9.4. Referencias y citas

Cuando el producto lo requiera, se deberán conservar referencias a:

- Documento.
- Archivo.
- Página.
- Sección.
- Imagen.
- Fecha.
- Fuente.
- Versión.

Las referencias deben permitir localizar el elemento original.

## 9.5. Exportación de paquetes

El sistema debe poder preparar archivos ZIP que incluyan diferentes resultados.

Ejemplo de estructura conceptual:

```text
resultado/
├── informe.pdf
├── informe.docx
├── evidencias/
│   ├── imagen_01.jpg
│   ├── imagen_02.jpg
│   └── documento_03.pdf
├── fuentes/
│   ├── documento_original_01.pdf
│   └── documento_original_02.docx
└── referencias/
    └── fuentes_utilizadas.md
```

La estructura será configurable según la solicitud.

Se deberá evitar incluir duplicados innecesarios y mantener una relación entre cada archivo exportado y su registro de origen.

## 9.6. Verificación del resultado

El sistema debería comprobar:

- Que el archivo se generó.
- Que puede abrirse.
- Que las referencias existen.
- Que los archivos solicitados están incluidos.
- Que el paquete no contiene elementos faltantes.
- Que las fuentes corresponden al producto.

Si no puede generar un resultado completo, debe informar qué falta.

---

# 10. Usuarios, espacios y aislamiento

## 10.1. Alcance del piloto

El desarrollo inicial se realizará con:

- Una instalación.
- Un usuario.
- Un espacio de información.
- Una base de información lógica.
- Un canal principal de comunicación.

Se busca validar el sistema antes de incorporar complejidad multiusuario.

## 10.2. Prueba ampliada

Se podrá probar posteriormente un escenario con dos usuarios que alimenten y consulten el mismo espacio.

Esto permitirá validar la identificación de remitentes, la procedencia y la consistencia de la información compartida.

## 10.3. Evolución futura

La arquitectura deberá permitir contemplar:

- Un usuario con un espacio privado.
- Otro usuario con su propio espacio privado.
- Dos o más usuarios compartiendo un espacio.
- Un usuario con acceso a varios espacios.
- Varios espacios aislados dentro de una instalación.

## 10.4. Conceptos separados

**Usuario:** identidad de quien interactúa.

**Espacio:** conjunto lógico de información y relaciones.

**Permiso:** capacidad de realizar determinadas operaciones sobre un espacio.

**Almacenamiento:** ubicación física de los archivos.

**Base de datos:** mecanismo utilizado para almacenar información estructurada.

No se debe asumir que un espacio equivale a un disco, una carpeta o una base de datos física.

## 10.5. Aislamiento

En una futura implementación multiusuario, el sistema deberá evitar que las consultas de un espacio recuperen información de otro sin autorización.

El aislamiento debe aplicarse a:

- Archivos.
- Metadatos.
- Índices.
- Relaciones.
- Versiones.
- Resultados.
- Exportaciones.
- Registros de actividad.

La separación lógica debe formar parte del diseño desde una etapa temprana, aunque la gestión avanzada de permisos no se implemente en el piloto.

---

# 11. Interfaz y comunicación

## 11.1. Telegram como candidato inicial

Se contempla Telegram Bot porque permite reutilizar una interfaz existente y reducir el esfuerzo de desarrollar una aplicación propia.

Se utilizaría para:

- Recibir texto.
- Recibir fotografías.
- Recibir audios.
- Recibir documentos.
- Recibir instrucciones.
- Entregar respuestas.
- Enviar archivos.
- Entregar resultados generados.

Su elección no está cerrada.

## 11.2. Separación de responsabilidades

La interfaz debe encargarse de la comunicación, no de administrar directamente la lógica de almacenamiento, clasificación y recuperación.

La lógica principal debe permanecer independiente de Telegram.

## 11.3. Limitaciones de archivos

Se debe estudiar el comportamiento de la API oficial de Telegram y las alternativas de servidor local de Bot API.

Hay que comprobar:

- Límites de descarga.
- Límites de carga.
- Tipos de archivo.
- Tamaños máximos.
- Tiempo de retención de actualizaciones.
- Reintentos.
- Identificación de mensajes.
- Envío de archivos grandes.

No se debe asumir que Telegram constituye almacenamiento permanente.

## 11.4. Futuras interfaces

Si se necesita otra interfaz, se podrá incorporar posteriormente:

- Aplicación web ligera.
- Interfaz de escritorio.
- Otro chatbot.
- API de integración.
- Cliente móvil.

Estas alternativas no forman parte del piloto inicial.

---

# 12. Arquitectura conceptual

## 12.1. Componentes lógicos

```text
                    USUARIO
                       |
                       v
              INTERFAZ DE ENTRADA
                 (Telegram)
                       |
                       v
              IDENTIFICACIÓN Y
                ENRUTAMIENTO
                       |
                       v
                 INGESTA
                       |
              +--------+--------+
              |                 |
              v                 v
        REGISTRO DE         CONSERVACIÓN
         RECEPCIÓN          DEL ORIGINAL
                                |
                                v
                       PROCESAMIENTO
                    +-----------+-----------+
                    |           |           |
                    v           v           v
                 AUDIO       IMAGEN      DOCUMENTOS
                    |           |           |
                    +-----------+-----------+
                                |
                                v
                      ORGANIZACIÓN
                    +-----------+-----------+
                    |           |           |
                    v           v           v
                 METADATOS   RELACIONES   VERSIONES
                    |           |           |
                    +-----------+-----------+
                                |
                                v
                       PERSISTENCIA
                    +-----------+-----------+
                    |           |           |
                    v           v           v
                ORIGINALES   DATOS       ÍNDICES
                            ESTRUCTURADOS
                    |           |           |
                    +-----------+-----------+
                                |
                                v
                       RECUPERACIÓN
                                |
                                v
                     ANÁLISIS Y GENERACIÓN
                                |
                                v
                         EXPORTACIÓN
                                |
                                v
                         RESPUESTA
```

## 12.2. Responsabilidades

Los componentes son separaciones lógicas. No implican que deban desplegarse como microservicios independientes.

La implementación inicial puede utilizar un monolito modular si ofrece simplicidad y mantenibilidad.

Se deberá evaluar una separación mayor únicamente cuando el volumen, disponibilidad o mantenimiento lo justifiquen.

## 12.3. Capas de almacenamiento

Se deben separar conceptualmente:

1. Archivos originales.
2. Datos estructurados.
3. Contenido extraído.
4. Índices de búsqueda.
5. Resultados generados.
6. Historial y eventos.

Una misma tecnología podría cubrir varias responsabilidades si demuestra ser adecuada.

## 12.4. Abstracción de almacenamiento

La lógica de negocio no debería depender de una ruta física específica ni de una API exclusiva de un proveedor.

Se deberá evaluar una interfaz de almacenamiento que permita:

- Guardar archivos.
- Recuperar archivos.
- Verificar existencia.
- Obtener metadatos.
- Eliminar o marcar elementos.
- Gestionar versiones.
- Obtener ubicaciones.
- Consultar integridad.

La implementación concreta podrá cambiar entre disco local, NAS, almacenamiento cloud u otros proveedores.

## 12.5. Abstracción de modelos

Los modelos deben consumirse a través de interfaces por capacidad.

Ejemplos:

- Transcripción.
- OCR.
- Análisis visual.
- Extracción documental.
- Clasificación.
- Embeddings.
- Generación.

No todas las tareas deben utilizar el mismo modelo.

Se debe poder reemplazar un proveedor sin modificar innecesariamente las reglas de negocio.

---

# 13. Almacenamiento, sincronización, respaldo y disponibilidad

## 13.1. Objetivo económico

Se busca evitar depender de cuotas pequeñas de almacenamiento cloud o de suscripciones que puedan bloquear el acceso a la información.

El volumen esperado debe estudiarse considerando periodos de seis meses y un año, con crecimiento futuro.

No se ha establecido todavía una capacidad numérica definitiva.

## 13.2. Escenarios de almacenamiento

### A. Centralizado en la nube

Los archivos principales se conservan en un servicio remoto.

Ventajas potenciales:

- Acceso desde diferentes equipos.
- Disponibilidad independiente del computador personal.
- Menor necesidad de administrar infraestructura local.
- Acceso compartido a los mismos archivos.

Limitaciones:

- Cuotas.
- Costos.
- Restricciones de API.
- Dependencia del proveedor.
- Privacidad.
- Políticas de almacenamiento.

### B. Centralizado local

Un computador, servidor o NAS conserva la copia principal.

Ventajas potenciales:

- Control sobre la capacidad.
- Independencia de cuotas cloud.
- Posibilidad de utilizar discos ampliables.
- Control de los originales.

Limitaciones:

- Disponibilidad del equipo.
- Conectividad.
- Mantenimiento.
- Seguridad física.
- Necesidad de respaldos.
- Acceso remoto.

### C. Distribuido

Los archivos se mantienen en diferentes ubicaciones.

Ventajas potenciales:

- Aprovechamiento de varios dispositivos.
- Posibilidad de evitar almacenamiento remoto permanente.
- Flexibilidad.

Limitaciones:

- Sincronización.
- Conflictos.
- Consistencia.
- Disponibilidad.
- Administración de múltiples ubicaciones.

### D. Híbrido

Combina almacenamiento principal con copias, réplicas o almacenamiento temporal.

Ventajas potenciales:

- Equilibrio entre control y disponibilidad.
- Respaldo selectivo.
- Acceso compartido.
- Posibilidad de reducir costos.

Limitaciones:

- Complejidad.
- Políticas de sincronización.
- Gestión de conflictos.
- Duplicación.
- Necesidad de verificar integridad.

## 13.3. No duplicar innecesariamente

Dos usuarios que acceden al mismo espacio no necesitan necesariamente dos copias completas de todos los archivos.

Se debe distinguir entre:

- Acceso compartido a una copia.
- Réplica sincronizada.
- Respaldo independiente.
- Caché local.
- Archivo temporal.

La redundancia debe responder a una política de disponibilidad y recuperación, no ser una duplicación automática de todo.

## 13.4. Respaldo

La sincronización no reemplaza los respaldos.

Se deberá definir:

- Frecuencia.
- Retención.
- Versiones.
- Ubicaciones.
- Verificación de integridad.
- Recuperación.
- Pruebas de restauración.

Se debe evaluar una estrategia que permita recuperar información incluso si la copia principal se corrompe o se elimina accidentalmente.

## 13.5. Colas

Se deben diferenciar:

**Cola de recepción:** registra elementos recibidos y pendientes de persistencia o procesamiento.

**Cola de procesamiento:** administra tareas de transcripción, OCR, extracción y clasificación.

**Cola de sincronización:** gestiona transferencias entre ubicaciones.

Las colas deben persistir ante reinicios y permitir reintentos controlados.

## 13.6. Operaciones idempotentes

Si una operación se ejecuta más de una vez, el sistema debe evitar generar archivos o registros duplicados de manera accidental.

Se debe estudiar el uso de identificadores de operación, identificadores de mensaje y hashes de contenido.

## 13.7. Conflictos de sincronización

Cuando un archivo se modifica en dos ubicaciones, el sistema no debe sobrescribir silenciosamente una de las versiones.

Se deberá evaluar:

- Versionamiento.
- Detección de cambios.
- Registro de conflictos.
- Conservación de ambas versiones.
- Resolución manual o automática según reglas.

## 13.8. Disponibilidad

Si el computador principal está apagado, el sistema podría continuar recibiendo información únicamente si existe un receptor y una cola persistente disponibles en otra ubicación.

Si no existe ese componente, se deberá aceptar que la recepción o el procesamiento no estarán disponibles durante ese periodo.

La arquitectura deberá definir explícitamente estas condiciones.

---

# 14. Seguridad, privacidad e integridad

## 14.1. Autenticación

En el piloto se utilizará un usuario, pero debe existir una forma de identificar de manera confiable quién puede interactuar con el sistema.

En Telegram se deberá evaluar una lista de identificadores autorizados y mecanismos adicionales de protección.

No basta con conocer el nombre visible del usuario.

## 14.2. Autorización

Las futuras operaciones deberán poder limitarse según usuario y espacio.

Se deberán diferenciar permisos de:

- Consulta.
- Incorporación.
- Modificación.
- Eliminación.
- Administración.
- Exportación.

## 14.3. Protección de credenciales

Las claves de API y credenciales no deben almacenarse directamente en archivos públicos o repositorios.

Se deberá evaluar un mecanismo seguro de configuración y gestión de secretos.

## 14.4. Integridad

Se debe poder comprobar que un archivo conservado corresponde al original recibido.

Se evaluará el uso de hashes criptográficos y verificaciones periódicas.

## 14.5. Eliminaciones

Una eliminación lógica y una eliminación física deben ser operaciones diferenciadas.

Se deberá definir qué sucede con:

- Originales.
- Versiones.
- Índices.
- Derivados.
- Relaciones.
- Respaldos.
- Resultados generados.

Una eliminación no debe romper silenciosamente la trazabilidad de documentos que ya utilizaron esa fuente.

**Decisión AC-04:** los archivos originales no se eliminan físicamente. Las eliminaciones contempladas son lógicas: marcas de estado, vigencia o descarte sobre su descripción y sus relaciones.

## 14.6. Información enviada a modelos externos

Se deberá documentar qué datos se envían a proveedores de IA.

La arquitectura debe permitir seleccionar procesamiento local o remoto según el tipo de información y los requisitos de privacidad.

---

# 15. Requisitos no funcionales

## 15.1. Rendimiento

La recuperación debe ser proporcional al volumen de información y evitar leer todos los archivos para resolver cada consulta.

El tiempo de procesamiento de archivos grandes dependerá del formato, modelo y recursos disponibles.

Se deberán establecer métricas durante el piloto.

## 15.2. Escalabilidad

El sistema debe permitir aumentar:

- Cantidad de archivos.
- Volumen de almacenamiento.
- Número de consultas.
- Usuarios.
- Espacios.
- Procesadores.
- Proveedores.

La escalabilidad no justifica implementar infraestructura distribuida desde el inicio.

## 15.3. Mantenibilidad

Se deberán separar responsabilidades y evitar que la lógica de negocio dependa de herramientas externas.

El código debe ser modular, verificable y documentado.

Se evaluarán principios SOLID, separación de responsabilidades, contratos entre componentes, pruebas automatizadas y manejo explícito de errores.

## 15.4. Observabilidad

Se deberá registrar información suficiente para conocer:

- Qué se recibió.
- Qué se procesó.
- Qué falló.
- Qué se reintentó.
- Qué se almacenó.
- Qué se recuperó.
- Qué se generó.
- Qué costo aproximado tuvo cada operación.

Los registros técnicos no deben contener innecesariamente el contenido sensible de los documentos.

## 15.5. Recuperación ante fallos

El sistema debe poder reiniciarse sin perder el estado de las operaciones pendientes.

Se deben definir mecanismos para:

- Reanudar procesos.
- Recuperar archivos.
- Reconstruir índices.
- Detectar inconsistencias.
- Restaurar respaldos.
- Evitar duplicaciones.

## 15.6. Portabilidad

Los archivos originales y los datos estructurados deben poder exportarse sin depender exclusivamente de una plataforma propietaria.

La portabilidad debe formar parte de la evaluación tecnológica.

---

# 16. Alcance y fases del proyecto

## Fase 1. Definición y análisis

- Consolidar requisitos.
- Definir modelo conceptual.
- Estudiar tecnologías.
- Comparar alternativas.
- Definir escenarios de almacenamiento.
- Establecer criterios de evaluación.

## Fase 2. Diseño

- Definir arquitectura.
- Definir modelo de datos.
- Definir contratos.
- Diseñar flujos.
- Definir persistencia.
- Definir recuperación.
- Definir trazabilidad.
- Diseñar pruebas.

## Fase 3. Piloto funcional

Un usuario y un espacio.

Capacidades a validar:

- Recepción.
- Conservación de originales.
- Procesamiento de formatos principales.
- Organización.
- Clasificación asistida.
- Recuperación.
- Generación.
- Exportación.
- Versionamiento básico.
- Persistencia de colas.

## Fase 4. Validación ampliada

Dos usuarios compartiendo el mismo espacio.

Se evaluará:

- Identificación.
- Procedencia.
- Acceso compartido.
- Consistencia.
- Duplicación.
- Modificaciones concurrentes.

## Fase 5. Evolución multiusuario

- Espacios privados.
- Espacios compartidos.
- Permisos.
- Aislamiento.
- Configuración de almacenamiento.
- Administración.

Estas fases no implican que el proyecto deba implementar todas las capacidades avanzadas desde el primer momento.

---

# 17. Criterios iniciales de aceptación

| Identificador | Criterio |
|---|---|
| CA-01 | El sistema recibe y registra correctamente una entrada. |
| CA-02 | Un archivo original se conserva antes de iniciar el procesamiento complejo. |
| CA-03 | Se puede identificar el origen de un archivo. |
| CA-04 | Un fallo de procesamiento no elimina el original. |
| CA-05 | Se pueden reanudar tareas pendientes. |
| CA-06 | El sistema clasifica información cuando dispone de suficiente contexto. |
| CA-07 | El sistema solicita aclaración cuando la clasificación es ambigua. |
| CA-08 | Se pueden localizar archivos mediante criterios definidos. |
| CA-09 | Se puede recuperar el original de un archivo localizado. |
| CA-10 | Se pueden recuperar archivos relacionados. |
| CA-11 | Un resultado generado puede vincularse con sus fuentes. |
| CA-12 | Se conservan versiones anteriores de los elementos versionados. |
| CA-13 | Se pueden identificar modificaciones relevantes. |
| CA-14 | Las contradicciones no provocan la eliminación automática de fuentes. |
| CA-15 | Se pueden distinguir información histórica y vigente. |
| CA-16 | Se pueden generar productos documentales. |
| CA-17 | Se pueden exportar colecciones de archivos. |
| CA-18 | Las operaciones repetidas no crean duplicaciones accidentales. |
| CA-19 | Los respaldos pueden verificarse y restaurarse. |
| CA-20 | El sistema puede cambiar el procesador de IA sin reconstruir su lógica principal. |

Estos criterios deberán detallarse con casos de prueba y resultados verificables durante el diseño.

## 17.1. Criterios generales de calidad

El sistema no se considerará funcional únicamente porque pueda recibir archivos o responder preguntas.

| Criterio | Qué se debe comprobar |
|---|---|
| Integridad | Los originales se conservan correctamente. |
| Clasificación | La información se organiza de forma coherente. |
| Recuperación | Se localizan los elementos solicitados. |
| Trazabilidad | Se puede identificar la fuente y evolución de los datos. |
| Precisión | Las respuestas y productos están respaldados por fuentes. |
| Eficiencia | No se procesan o consultan datos innecesarios. |
| Resiliencia | Las interrupciones no provocan pérdida de información. |
| Portabilidad | Los datos pueden trasladarse y restaurarse. |
| Mantenibilidad | Los componentes pueden evolucionar sin acoplamiento excesivo. |
| Economía | Los costos se mantienen dentro de límites razonables. |

---

# 18. Inventario tecnológico y antecedentes de investigación

## 18.1. Estado y advertencia

Esta sección reúne todas las tecnologías, herramientas, servicios y proyectos que aparecieron en las páginas originales de Notion y en las conversaciones posteriores.

**Ninguna de estas tecnologías está seleccionada oficialmente.**

La documentación original de Notion contenía una propuesta inicial basada en una bóveda local, Markdown, Obsidian, Telegram, n8n, Syncthing y agentes conectados a archivos locales.

Esa propuesta no debe interpretarse como arquitectura aprobada. Por la decisión AC-06 queda desestimada como referencia de diseño.

El proyecto ha evolucionado hacia una visión más general, en la que el almacenamiento, la interfaz, la organización y la recuperación deben evaluarse de acuerdo con los requisitos.

Por tanto:

- Las ideas conceptuales de Notion pueden conservarse si siguen siendo útiles.
- Las herramientas mencionadas en Notion quedan sujetas a evaluación.
- Obsidian no es obligatorio.
- Markdown no es obligatorio como formato interno.
- Syncthing no está seleccionado.
- n8n no está seleccionado.
- Telegram es un candidato inicial, no una dependencia arquitectónica.
- La propuesta de almacenamiento local no descarta almacenamiento cloud.
- La propuesta de agentes locales no impide utilizar servicios remotos.
- Las herramientas nuevas tampoco se adoptan automáticamente.

## 18.2. Canal de captura

| Tecnología | Posible utilidad | Evaluación preliminar |
|---|---|---|
| Telegram Bot API | Interfaz de recepción y entrega. | Alta plausibilidad para el piloto por simplicidad y capacidad de interacción. Deben revisarse límites y funcionamiento con archivos grandes. |
| WhatsApp Business API | Interfaz alternativa. | Posible, pero configuración, políticas y costos pueden hacerla menos conveniente para el piloto. |

## 18.3. Orquestación

| Tecnología | Posible utilidad | Evaluación preliminar |
|---|---|---|
| n8n self-hosted | Automatización de flujos e integración de servicios. | Plausible para prototipos y procesos de integración. Se debe evaluar si la lógica central se mantiene mejor en código. |
| n8n Cloud | Automatización administrada. | Cómodo, pero introduce costos y dependencia de servicio. |
| Make | Automatización visual. | Útil para pruebas, aunque los costos por volumen pueden limitar su uso continuo. |
| Python | Servicios, procesamiento, integraciones y automatizaciones propias. | Muy plausible como alternativa de implementación por flexibilidad y ecosistema. |
| VPS | Ejecución remota permanente. | Depende de la arquitectura y disponibilidad requerida. |

## 18.4. Audio e inteligencia artificial

| Tecnología | Posible utilidad | Evaluación preliminar |
|---|---|---|
| OpenAI Whisper | Transcripción de audio. | Muy pertinente para investigar. Se debe comparar ejecución local, consumo de recursos y servicios alojados. |
| Gemini Flash | Análisis multimodal y procesamiento ligero. | Alternativa por evaluar según costo, calidad y condiciones de uso. |
| Gemini 2.5 Flash | Clasificación y análisis. | Alternativa histórica mencionada en Notion; comprobar vigencia antes de una decisión. |
| GPT-4o-mini | Clasificación y procesamiento ligero. | Alternativa histórica mencionada; comprobar disponibilidad y vigencia. |
| Claude Haiku | Clasificación y tareas de bajo costo relativo. | Alternativa discutida, pendiente de pruebas comparativas. |
| Claude Sonnet | Análisis y generación complejos. | Alternativa para tareas que requieran mayor capacidad. |
| OCR | Extracción de texto desde imágenes y escaneos. | Capacidad necesaria. Se deben comparar motores locales y servicios remotos. |

La selección de modelos debe basarse en tareas y pruebas reales, no en preferencias de marca.

También se debe estudiar el costo total de una operación, no únicamente el precio por token: almacenamiento, transferencia, procesamiento, reintentos y mantenimiento forman parte del costo.

## 18.5. Almacenamiento y sincronización

| Tecnología o alternativa | Posible utilidad | Evaluación preliminar |
|---|---|---|
| Disco local | Almacenamiento de originales. | Muy plausible para reducir costos cloud, sujeto a respaldo y disponibilidad. |
| Disco externo | Respaldo independiente. | Plausible como complemento, no como única estrategia. |
| NAS | Almacenamiento centralizado en red. | Plausible si se necesita disponibilidad compartida y capacidad ampliable. |
| Google Drive | Almacenamiento y transferencia. | Alternativa sencilla, limitada por cuota y condiciones del servicio. |
| Varias cuentas Google | Capacidad nominal combinada. | Requiere estudiar administración, cuotas independientes, permisos y restricciones. |
| rclone | Transferencia y administración de almacenamiento remoto. | Muy pertinente para investigar integración entre proveedores y automatización de copias. |
| rclone Union | Vista unificada de varios remotos. | Interesante para distribuir almacenamiento, pero no constituye una cuota única ni garantiza redundancia. |
| Syncthing | Sincronización entre equipos. | Plausible en escenarios de comunicación directa y dispositivos disponibles. No resuelve por sí solo todos los escenarios de disponibilidad. |
| GitHub privado | Historial de archivos de texto y código. | Puede servir para documentación y versionamiento de ciertos contenidos, pero no es el almacenamiento general de originales pesados. |
| Almacenamiento híbrido | Combinación de ubicaciones. | Modelo potencialmente adecuado, pendiente de análisis de costos y complejidad. |

## 18.6. Bases de datos y procesamiento de datos

| Tecnología o familia | Posible utilidad | Evaluación preliminar |
|---|---|---|
| Bases de datos relacionales SQL | Metadatos, relaciones, usuarios, versiones y estados. | Muy pertinente para evaluar como núcleo de información estructurada. |
| Bases de datos documentales | Información con estructuras flexibles. | Alternativa según la naturaleza del modelo y las consultas. |
| Índices de búsqueda textual | Localización de contenido. | Capacidad muy pertinente. Se debe comparar implementación integrada o especializada. |
| Bases de datos vectoriales | Recuperación semántica. | No obligatorias. Su necesidad dependerá de las pruebas de recuperación. |
| Apache Spark SQL | Procesamiento y consultas de grandes volúmenes de datos. | Alternativa mencionada por el amigo del usuario. Su plausibilidad para el piloto es baja mientras no exista una escala que justifique su complejidad. |

Spark SQL no debe confundirse con una base de datos documental o un almacenamiento de archivos. Es una tecnología de procesamiento de datos que debe justificarse por volumen y tipo de trabajo.

## 18.7. Organización y visualización

| Tecnología | Posible utilidad | Evaluación preliminar |
|---|---|---|
| Markdown | Archivos de texto estructurados. | Formato abierto y portable; puede ser útil, pero no debe imponerse a todos los datos. |
| Obsidian | Visualización y navegación de una bóveda local. | Alternativa de interfaz. No es obligatorio ni debe determinar el modelo interno. |
| Enlaces `[[...]]` | Relaciones entre notas. | Mecanismo posible para una representación documental; no constituye una obligación arquitectónica. |

## 18.8. Agentes y herramientas de trabajo

| Tecnología | Posible utilidad | Evaluación preliminar |
|---|---|---|
| Claude Desktop | Interacción con archivos y herramientas conectadas. | Alternativa para experimentar con consultas y análisis locales. |
| MCP | Conexión entre modelos y herramientas externas. | Protocolo pertinente si se necesita exponer capacidades del sistema a diferentes agentes. |
| Cursor | Desarrollo y trabajo asistido sobre archivos. | Herramienta de desarrollo, no componente obligatorio del sistema en producción. |
| Claude Code | Desarrollo y automatización de tareas sobre proyectos. | Herramienta de desarrollo y posible experimentación, no arquitectura central. |

## 18.9. Proyectos de referencia identificados en Notion

| Proyecto | Referencia | Qué se pretendía investigar |
|---|---|---|
| Agent Second Brain | https://github.com/smixs/agent-second-brain | Captura mediante Telegram, procesamiento multimedia y organización en Obsidian. |
| Notes-Bot | https://github.com/fahadhasin/notes-bot | OCR, transcripción, consultas y conexión con servicios de almacenamiento. |
| Hermify | https://www.hermify.io/en/blog/ai-second-brain-self-hosted-agent | Agente conectado a Telegram y bóveda mediante MCP. |

Estos proyectos deben revisarse como referencias de implementación. No se ha decidido reutilizar su código ni adoptar su arquitectura.

## 18.10. Observaciones sobre algunas alternativas

**Whisper:** es una alternativa pertinente para transcripción, pero se debe comparar la ejecución local frente a servicios remotos, considerando hardware, velocidad, calidad y costos.

**Apache Spark SQL:** es una tecnología de procesamiento y consulta de datos a gran escala. No debe confundirse con una base de datos documental convencional. Su adopción tendría que justificarse por volumen y necesidades reales.

**rclone:** merece una investigación específica para almacenamiento remoto, transferencia y unión de proveedores. Se debe comprobar su comportamiento ante límites de cuota, errores y distribución de archivos.

**Syncthing:** puede ser útil cuando los dispositivos pueden comunicarse directamente, pero debe estudiarse su funcionamiento en escenarios donde el equipo principal está apagado o detrás de redes con restricciones.

**Google Drive:** puede ofrecer una alternativa sencilla de almacenamiento o transferencia, pero se deben evaluar los límites de capacidad, políticas de cuenta, administración de varias cuentas y dependencia del servicio.

**Obsidian:** es una herramienta de visualización y trabajo con archivos locales; no debe confundirse con el motor de almacenamiento, la base de datos o el sistema completo.

**n8n y Make:** son alternativas para orquestación. Se debe comparar el costo de operación, la complejidad de los flujos y el grado de control necesario frente a una implementación propia.

**Modelos de IA:** Gemini, GPT y Claude son alternativas intercambiables que deben evaluarse por tarea. No se debe elegir un proveedor único para todas las operaciones sin comprobar que sea la mejor opción.

## 18.11. Evaluación inicial de plausibilidad

Esta evaluación es orientativa y no sustituye una investigación técnica.

| Alternativa | Pertinencia para el proyecto | Observación |
|---|---|---|
| Telegram | Alta para el piloto | Reduce trabajo de interfaz. |
| Python | Alta | Ecosistema amplio para archivos, IA y automatización. |
| SQL relacional | Alta | Puede organizar metadatos, relaciones y trazabilidad. |
| Almacenamiento local | Alta | Ayuda a controlar costos y capacidad. |
| rclone | Media-alta | Interesante para gestionar almacenamiento remoto. |
| Whisper | Alta para audio | Debe probarse con recursos disponibles. |
| OCR | Alta | Necesario para documentos escaneados e imágenes. |
| Búsqueda híbrida | Alta como capacidad | Implementación pendiente de comparación. |
| Syncthing | Condicional | Depende del escenario de conectividad. |
| n8n | Condicional | Útil para integración; no necesariamente para toda la lógica. |
| Obsidian | Condicional | Interfaz opcional, no núcleo del sistema. |
| Google Drive | Condicional | Conveniencia frente a cuotas y dependencia. |
| MCP | Condicional | Útil para interoperabilidad con agentes. |
| Spark SQL | Baja para el piloto | Puede ser excesivo sin necesidades de procesamiento masivo. |

---

## 18.12. Alternativas de alojamiento del servicio activo

Registro del 04-dic-2026. **Ninguna alternativa es oficial**; la elección se hace en C09 con cuatro criterios: costo mensual real, si exige tarjeta, riesgo de cobro inesperado y cómo se limita, y esfuerzo de mantenimiento.

El servicio activo es la máquina siempre encendida que ejecuta el núcleo del sistema y el servidor propio del canal (C07). Los originales no se guardan en ella (AC-16); solo el sistema, la base de datos, los índices y los temporales.

### A. Equipo propio en casa

Un equipo pequeño del usuario, formateado con una distribución Linux para servidor, siempre encendido.

| Recurso | Mínimo | Recomendado | Para qué |
|---|---|---|---|
| Procesador | 2 núcleos de 64 bits | 4 núcleos | Servicio, servidor del canal, búsquedas, armado de paquetes |
| Memoria | 4 GB | 8 GB | Base de datos, índices de búsqueda, procesamiento simultáneo |
| Disco | 64 GB, preferiblemente SSD | 128 GB SSD | Sistema, base de datos, índices y temporales |
| Red | Conexión estable por cable | Cable y router estable | Recibir y subir a la nube |
| Energía | — | Regulador o UPS pequeña | Evitar caídas por cortes de luz |

- No requiere abrir puertos: el servicio consulta periódicamente al canal (C07).
- Si se quiere transcribir audio en el propio equipo, se necesitan 8 GB o más, y la transcripción será lenta.
- Equipos de 32 bits o muy antiguos pueden no ejecutar los componentes actuales.
- Ventajas: sin tarjeta y sin costo mensual de alojamiento; compra única si no se tiene el equipo.
- Limitaciones: recursos limitados; depende de la luz y el internet del hogar; mayor esfuerzo de instalación y mantenimiento; la ventana de 24 horas del canal (C07) obliga a recuperar el equipo pronto ante cualquier falla.
- Características del equipo disponible del usuario: pendientes.

### B. Máquinas en la nube con nivel gratuito

| Opción | Qué ofrece gratis | Observaciones |
|---|---|---|
| Oracle Cloud, máquinas Arm | Cupo gratuito reducido en junio de 2026 a 2 OCPU y 12 GB de memoria | Exige tarjeta para verificar la cuenta; cobra si se supera el cupo |
| Google Cloud, e2-micro | Una máquina e2-micro al mes en algunas regiones de Estados Unidos, con 30 GB de disco | Exige tarjeta; probablemente insuficiente para el procesamiento |

### C. Servidor privado virtual de pago

Una máquina pequeña de pago, de pocos dólares al mes. Costo predecible, sin depender del hogar. Se cotiza en C09.

# 19. Revisión de la propuesta original de Notion

## 19.1. Qué se conserva conceptualmente

De la documentación original de Notion se mantienen ideas que siguen siendo relevantes:

- Captura mediante un canal de mensajería.
- Procesamiento de diferentes formatos.
- Conservación de originales.
- Organización automática.
- Metadatos y relaciones.
- Recuperación selectiva.
- Generación bajo demanda.
- Referencias a fuentes.
- Procesamiento separado de la recepción.

Estas ideas siguen alineadas con la visión actual.

## 19.2. Qué queda sujeto a revisión

Las siguientes propuestas originales no deben asumirse como decisiones:

- Bóveda local obligatoria.
- Markdown como formato central.
- Obsidian como visor principal.
- Telegram como único canal.
- n8n como orquestador.
- Syncthing como mecanismo de sincronización.
- Google Drive como buzón temporal.
- GitHub privado como almacenamiento.
- Claude Desktop como agente principal.
- Cursor o Claude Code como mecanismos de generación.
- Una estructura de carpetas predefinida.
- Un sistema RAG convencional como mecanismo único de recuperación.

Cada una se evaluará por separado.

## 19.3. Qué debe evitarse

No se debe trasladar automáticamente la estructura anterior a la nueva arquitectura.

El proyecto no debe convertirse en:

- Una bóveda de Obsidian con un bot.
- Un sistema de carpetas con IA.
- Una automatización de n8n que dependa de proveedores específicos.
- Una base vectorial que contenga todo sin distinción.
- Un conjunto de documentos Markdown que sustituya los originales.
- Un sistema de consulta que únicamente devuelva resúmenes.

La solución debe responder a las necesidades de información, no a las limitaciones de una herramienta inicial.

## 19.4. Notion como documentación

Notion puede continuar utilizándose como entorno para documentar el proyecto, registrar decisiones y mantener investigación.

Eso es independiente de que Notion forme parte o no del sistema que se construirá.

La documentación del proyecto no debe confundirse con el almacenamiento operativo de los datos que administrará la aplicación.

---

# 20. Preguntas pendientes para cerrar los requisitos

## 20.1. Volumen y capacidad

- ¿Cuántos archivos se espera incorporar por día o semana? Sin estimación; no debe fijarse un valor. El Capítulo 2 trabajará con escenarios holgados, sin exagerar.
- ¿Qué tamaño promedio tendrán?
- ¿Cuánto espacio se estima para seis meses y un año? Horizonte acordado: 6 a 12 meses de información; el cálculo se hace en el Capítulo 2.
- ~~¿Qué proporción será de imágenes, audio y documentos?~~ Se almacenan fotos y documentos (PDF, Word, Excel y similares). El audio solo como texto (AC-12).
- ~~¿Se incorporarán archivos de video?~~ No (AC-13).
- ¿Qué crecimiento se espera?

## 20.2. Conservación

- ~~¿Se conservarán todos los originales indefinidamente?~~ Sí (AC-04).
- ~~¿Habrá políticas de eliminación?~~ Sí: depuración periódica decidida y confirmada por el usuario (AC-15); fuera de ella, solo marcas lógicas (AC-04).
- ¿Qué elementos requieren respaldo prioritario?
- ¿Se necesita una copia externa permanente?
- ¿Qué tiempo de recuperación se considera aceptable?

## 20.3. Organización

- ~~¿El sistema podrá crear nuevas categorías automáticamente?~~ La organización surge de la información desde un espacio vacío (AC-01, AC-02); falta definir qué creaciones requieren confirmación.
- ¿Qué modificaciones puede realizar sin autorización?
- ¿Qué decisiones deben requerir confirmación?
- ¿Cómo se administrarán entidades ambiguas?
- ¿Cómo se evitará la fragmentación excesiva de categorías?

## 20.4. Versionamiento y contradicciones

- ¿Qué elementos necesitan versionamiento completo?
- ¿Qué cambios deben quedar registrados?
- ¿Qué contradicciones requieren intervención humana? Parcialmente resuelto: alcance de detección en AC-10; la intervención se define en el Capítulo 1.
- ~~¿Cómo se definirá la autoridad de una fuente?~~ Resuelto en AC-11.
- ¿Cómo se gestionarán afirmaciones sin fecha clara?
- ¿Qué nivel de detalle debe tener la reconstrucción histórica?

## 20.5. Generación

- ~~¿Qué formatos de salida son prioritarios?~~ Word, PDF, Excel y ZIP; presentaciones en PDF (C06).
- ¿Qué nivel de edición posterior se espera?
- ¿Cómo se gestionarán plantillas?
- ¿Qué formatos deben conservar imágenes y referencias?
- ¿Qué productos necesitan exportaciones con fuentes?

## 20.6. Operación

- ¿Qué equipo estará disponible? Candidato registrado el 04-dic-2026: un equipo pequeño del usuario, a formatear con una distribución Linux para servidor, siempre encendido en casa. Requisitos orientativos: mínimo 2 núcleos de 64 bits, 4 GB de memoria y 64 GB de disco SSD; recomendado 4 núcleos, 8 GB y 128 GB. Se evalúa en C09 frente a las opciones en la nube (costo real, tarjeta, riesgo de cobro, mantenimiento, dependencia de la luz e internet del hogar). Datos confirmados el 06-dic-2026: Toshiba portátil, Intel Core i3-2350M (2 núcleos, 4 hilos, 2,3 GHz), 8 GB de memoria, disco de unos 500 GB; cumple. Se recomienda cambiar a SSD si el disco es mecánico (ver C09, P-03).
- ¿Qué recursos de hardware tiene?
- ¿Se mantendrá un servidor encendido?
- ¿Qué tareas pueden ejecutarse localmente?
- ¿Qué tareas pueden depender de servicios remotos?
- ¿Qué grado de mantenimiento se considera aceptable?

---

# 21. Próximas actividades de análisis y diseño

Se recomienda avanzar en el siguiente orden.

## 21.1. Definir el modelo conceptual de información

Identificar las entidades y relaciones principales:

- Usuario.
- Espacio.
- Archivo.
- Recepción.
- Fuente.
- Contenido extraído.
- Entidad.
- Afirmación.
- Relación.
- Versión.
- Evento.
- Contradicción.
- Resultado.
- Exportación.
- Tarea de procesamiento.

El objetivo será definir cómo se representa la información sin depender todavía de una base de datos concreta.

## 21.2. Investigar almacenamiento

Comparar alternativas locales, cloud e híbridas con escenarios de volumen reales.

Se deberán calcular costos y limitaciones, incluyendo transferencia, redundancia y mantenimiento.

## 21.3. Diseñar recuperación

Evaluar búsqueda estructurada, textual, semántica e híbrida.

Se debe probar la recuperación de archivos exactos, no únicamente respuestas generadas.

## 21.4. Diseñar trazabilidad

Definir cómo se registran versiones, modificaciones, procedencia, contradicciones y evolución temporal.

Esta parte debe diseñarse antes de elegir una estructura de datos definitiva.

## 21.5. Seleccionar tecnologías

Realizar una comparación fundamentada.

Cada selección deberá tener:

- Requisitos asociados.
- Alternativas comparadas.
- Ventajas.
- Limitaciones.
- Costos.
- Complejidad.
- Riesgos.
- Justificación.
- Estrategia de reemplazo.

## 21.6. Elaborar el SDD

Una vez cerradas las decisiones principales, elaborar el documento de diseño de software con:

- Arquitectura.
- Componentes.
- Interfaces.
- Modelo de datos.
- Flujos.
- Persistencia.
- Seguridad.
- Errores.
- Sincronización.
- Recuperación.
- Pruebas.
- Despliegue.

---

# 22. Criterio final del proyecto

El sistema debe diseñarse alrededor de la información que necesita administrar y de los resultados que debe permitir obtener.

No debe quedar condicionado por una aplicación de notas, un proveedor de IA, una base de datos vectorial, una plataforma de almacenamiento o un canal de comunicación.

Su valor principal estará en poder:

1. Recibir información de distintas fuentes.
2. Conservarla sin perder sus originales.
3. Comprenderla y organizarla.
4. Relacionarla con información anterior.
5. Identificar cambios y contradicciones.
6. Reconstruir su evolución.
7. Encontrar elementos específicos.
8. Recuperar documentos e imágenes originales.
9. Elaborar productos respaldados por sus fuentes.
10. Entregar resultados y colecciones completas.
11. Mantener todo ello de forma sostenible y extensible.

**La arquitectura deberá permitir que el sistema crezca sin que sea necesario reconstruir su núcleo cada vez que cambie el volumen, el tipo de información, el modelo de IA, el proveedor de almacenamiento o la cantidad de usuarios.**

Este documento constituye la base conceptual para iniciar el análisis formal de requisitos y el diseño de la solución. Las tecnologías y decisiones de implementación permanecerán abiertas hasta que exista evidencia suficiente para seleccionarlas.