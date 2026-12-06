# SGI-BASE-001 · Capítulo 6: Generación y exportación

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 6 — Generación y exportación |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 6.6, 9, 20.5 |

## 1. Propósito y alcance

Define cómo el sistema convierte lo almacenado en productos (informes, compendios, rúbricas, matrices, tablas, colecciones) respaldados por sus fuentes, y cómo los entrega con sus evidencias.

- **Regla principal:** nada se afirma en un resultado sin una fuente citada (DR-06). Si no hay respaldo, se dice (7.6).
- **Entradas:** C03 (solicitud R6, contexto por niveles, vigencia) y C05 (contradicciones abiertas, nunca presentadas como hechos).
- **Sin tecnologías (AC-07):** los formatos se nombran porque son requisito; las herramientas se eligen en C10.

## 2. Tipos de resultado y formatos

| Resultado | Ejemplos | Formato |
| --- | --- | --- |
| Documento de texto | Informe, compendio, guía, análisis, documento técnico | Word (editable) y PDF |
| Documento con evidencias | Informe con fotos y referencias | Word con imágenes y PDF |
| Tabla o matriz | Rúbrica, matriz, consolidado, datos | Excel |
| Presentación | Resumen para exponer | PDF (no se genera PowerPoint) |
| Colección | Fotos de un periodo, documentos de una actividad | ZIP con índice |
| Respuesta breve | Resumen, dato con fuente | Mensaje en el canal |

Formatos del sistema: Word, PDF, Excel y ZIP (acordado 04-dic-2026).

## 3. Flujo de generación

```text
Solicitud ─> Estructura ─> Recuperar por sección ─> Redactar con citas por id
             (plantilla       (C03)                        │   ^
              o propuesta)                                 v   │ si falla
                         Entregar <─ Dar formato <─ Verificar ─┘
                    (con paquete    (Word, PDF,    (citas, vigencia)
                     de fuentes)     Excel)
```

Un resultado se arma por secciones; la IA nunca recibe todo el periodo de una vez. La redacción usa el modelo de mejor calidad disponible; la verificación, uno pequeño.

## 4. Plantillas e instrucciones recurrentes

- Se registran enviándolas como archivo o describiéndolas en texto; quedan como elementos de tipo plantilla, con nombre y versiones.
- Se usan por nombre o alias ("con el formato del colegio"); si el archivo tiene marcadores, el resultado los respeta.
- Sin plantilla, el sistema propone una estructura y la muestra antes de redactar solo si el encargo es largo (más de cinco secciones), por AC-19.
- Los resultados nuevos usan la versión vigente de la plantilla; los anteriores conservan la que usaron.

## 5. Evidencias, citas y referencias

### Selección de evidencias (9.3)

1. Se identifican las afirmaciones que necesitan respaldo.
2. Se buscan evidencias por relación (*es evidencia de*, *es material de*), no por parecido.
3. Máximo configurable por actividad (por ejemplo, 3 fotos); el resto queda en el paquete de fuentes.
4. Nunca se inserta una imagen solo por ser del mismo tema.

### Citas (9.4)

- Marca breve en el texto, por ejemplo [3].
- Sección de fuentes con título, fecha, ubicación exacta (página, hoja, minuto), identificador y nombre en el paquete.
- Pie en cada foto con fecha, actividad y referencia.
- Lo que viene de una interpretación de IA se redacta como descripción, no como hecho.
- Datos en contradicción: se advierten citando ambas fuentes, o se omiten y se informa al entregar.
- Encargos sobre lo vigente usan solo lo vigente; encargos sobre la evolución citan cada versión con su fecha.
- Estilo de cita configurable (numeración por defecto, o el que pida la plantilla).

## 6. Verificación del resultado (9.6)

| Comprobación | Cómo | Si falla |
| --- | --- | --- |
| El archivo se generó y abre | Se abre con un lector del formato | Se regenera |
| Toda cita apunta a algo que existe | Cada marca tiene un identificador válido del espacio | Se quita la afirmación o se busca respaldo |
| Toda afirmación factual tiene cita | Se comparan afirmaciones con citas | Se corrige |
| Las fuentes dicen lo que se afirma | Un modelo pequeño compara afirmación y fragmento | Se corrige |
| Imágenes pedidas incluidas | Se cuentan y comparan con la selección | Se incluyen o se informa |
| Nada histórico o en contradicción como vigente | Se revisa la vigencia de cada fuente | Se corrige o se informa |
| Nada depurado | Ninguna cita a elementos depurados | Se quita |
| Paquete completo | Cada archivo del índice existe y coincide con su huella | Se rehace |

Si no puede corregir, entrega e informa exactamente qué falta.

## 7. Exportación de paquetes (9.5)

```text
informe-castellano-julio-2026/
├── informe-castellano-julio-2026.docx
├── informe-castellano-julio-2026.pdf
├── evidencias/
│   ├── 2026-07-12_actividad-lectura_01.jpg
│   └── 2026-07-12_actividad-lectura_02.jpg
├── fuentes/
│   └── 2026-07-10_planeacion-unidad-2_v2.pdf
└── indice.csv
```

- Nombres legibles con fecha, entidad y título, aunque en almacenamiento se guarden por huella.
- Índice con nombre, identificador, huella, fecha, descripción y dónde se cita.
- Sin duplicados; archivos originales exactos con huella verificada.
- Paquetes pequeños por el canal; grandes por enlace temporal (C02, C07).

## 8. Trazabilidad y versiones (6.6)

- Se registra solicitud, instrucciones, plantilla y versión, fuentes con versión exacta, modelo, fecha y archivo.
- Regenerar crea una nueva versión; la anterior se conserva.
- Un resultado editado y devuelto por el usuario es nueva versión del resultado, con autoridad de nivel 4 (AC-11).
- Si una fuente cambia después, el resultado no se modifica, pero se avisa al consultarlo.
- "Las fotos que usaste en el informe de julio" entrega exactamente esas (Escenario E).

## 9. Métricas y decisiones

| Métrica | Qué mide | Meta obligatoria |
| --- | --- | --- |
| Afirmaciones respaldadas | Afirmaciones factuales con cita válida | 100 % |
| Citas fieles | El fragmento citado dice lo que se afirma | ≥ 95 % |
| Evidencias pertinentes | Imágenes que corresponden a la afirmación | ≥ 95 % |
| Archivos válidos | Abren sin error | 100 % |
| Paquetes completos | Todos los archivos y huellas correctos | 100 % |
| Contradicciones como hechos | Datos en contradicción sin advertencia | 0 |
| Útil sin rehacer | Aceptados con máximo una corrección | ≥ 80 % |

Medidas con al menos 20 encargos reales del piloto (AC-17, AC-18).

| Id | Decisión | Base |
| --- | --- | --- |
| DG-01 | Formatos: Word, PDF, Excel y ZIP; presentaciones en PDF; no se genera PowerPoint. | Acordado 04-dic-2026 |
| DG-02 | Generación por pasos: estructura, recuperación por sección, redacción con citas, verificación, formato y entrega. | Sección 3 |
| DG-03 | Plantillas con nombre y versiones; estructura previa solo en encargos largos. | Sección 4 |
| DG-04 | Evidencias por relación con la afirmación, con máximo por actividad. | 9.3 |
| DG-05 | Toda afirmación factual con cita; interpretaciones como tales; contradicciones advertidas. | 9.4, 7.6 |
| DG-06 | Verificación automática antes de entregar. | 9.6 |
| DG-07 | Paquetes con estructura fija, nombres legibles, índice y originales exactos. | 9.5 |
| DG-08 | Resultados registrados y versionados; aviso si sus fuentes dejan de ser vigentes. | 6.6 |
