# SGI-BASE-001 · Capítulo 5: Organización y clasificación

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 5 — Organización y clasificación |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 5, 7, 20.3, 20.4 |

## 1. Propósito y alcance

Define cómo trabaja el clasificador de la etapa E7 (C04): qué decide, con qué información, cómo evita categorías duplicadas o fragmentadas, cómo detecta versiones y contradicciones y cómo mejora con las correcciones.

- **Reglas acordadas que aplica:** AC-01 (espacio vacío con propósito), AC-02 (clasificación multidimensional), AC-03 y AC-09 (pregunta o aviso), AC-10 (contradicciones con solapamiento), AC-11 (autoridad) y AC-19 (mínima interrupción).
- **Produce:** dimensiones, entidades, relaciones, afirmaciones y aclaraciones de C01.
- **Sin tecnologías (AC-07):** el modelo concreto se elige en C10 con las métricas de la sección 8.

## 2. Qué decide el clasificador

| Propuesta | Ejemplo | Concepto de C01 |
| --- | --- | --- |
| Título legible | "Taller de comprensión lectora" | Elemento |
| Fecha de acontecimiento, con precisión y origen | 2026-07-12, día, dicho por el usuario | Elemento |
| Acontecimiento al que pertenece | "Actividad de lectura del 12-jul" | Entidad de tipo acontecimiento |
| Valores de dimensiones | Asignatura = castellano; tipo = taller | Dimensión y entidad |
| Otras entidades mencionadas | Personas, lugares, documentos citados | Entidad + *hace referencia a* |
| Relación con elementos existentes | *Es evidencia de*, *es material de*, *posible versión de*, *posible duplicado de* | Relación |
| Afirmaciones sensibles a la vigencia | "Evaluación el 22-ago" (solo en los casos de AC-10) | Afirmación |

Cada propuesta lleva confianza entre 0 y 1 y la evidencia que la apoya.

## 3. Qué contexto recibe

Nunca el espacio completo; un paquete compacto armado sin IA:

| Parte | Contenido | Por qué |
| --- | --- | --- |
| Propósito del espacio | Descripción del espacio | Orienta qué dimensiones tienen sentido |
| Lo nuevo | Texto del usuario, extracción resumida, descripción si es imagen | Lo que hay que clasificar |
| Contexto de conversación | Otros elementos y textos del mismo contexto (AC-14) | "Todo esto es del taller del 12" |
| Catálogo del espacio | Dimensiones con descripción; entidades con alias y número de elementos | Reutilizar antes de crear |
| Candidatos cercanos | Hasta 10 elementos parecidos, con su ficha | Versiones, duplicados y acontecimientos existentes |
| Aclaraciones relevantes | Respuestas y correcciones anteriores sobre esas entidades | No repetir errores ni preguntas |

Con cientos de entidades se envían todas las dimensiones y solo las entidades candidatas.

## 4. Proceso de clasificación

```text
Armar paquete ──> Proponer ──> Reutilizar o crear ──> Comparar
(sin IA)          (IA, con     (reglas sección 5)     (si hay solapamiento)
                  confianza)                               │
                                                           v
         Avisar <──────── Registrar <──────────── Aplicar política
     ("organizado", C04)  (relaciones y eventos)  (aviso o pregunta)
```

La IA solo interviene en proponer. Política (AC-09): lo nombrado por el usuario se aplica solo; lo inferido con una candidata clara se aplica y se avisa; lo ambiguo, las fusiones y las nuevas versiones se preguntan. Las correcciones vuelven al paso 1 como aclaraciones guardadas.

## 5. Dimensiones y entidades sin duplicar ni fragmentar

### Orden de decisión

1. **Coincidencia exacta** con nombre o alias (sin distinguir mayúsculas, tildes ni espacios): se reutiliza.
2. **Coincidencia aproximada:** se propone como alias. Es pregunta (AC-09), salvo errores de tipeo evidentes, que se resuelven solos y se avisan.
3. **Valor nuevo en una dimensión existente:** se crea la entidad y se avisa.
4. **Valor sin dimensión:** dimensión nueva con aviso, solo si el usuario la nombró o el valor no cabe como entidad suelta.

### Contra la fragmentación

- Jerarquía en vez de duplicar: "unidad 2" es *parte de* castellano.
- Con más de 8 dimensiones, el sistema lo señala en el siguiente aviso.
- Revisión del catálogo solo a pedido (por ejemplo, con la depuración de AC-15): propone fusiones; nada se fusiona sin confirmación.
- El nombre visible es el que usó el usuario; las variantes quedan como alias.

## 6. Versiones y contradicciones

### Versiones

Se propone versión cuando coinciden tipo de elemento, título (o marcas como "v2", "final", "corregida"), entidades principales y contenido parecido pero no idéntico. Si el usuario lo dice, se registra directamente; si no, es pregunta.

### Contradicciones (AC-10)

1. Solo con elementos que comparten acontecimiento o entidad principal.
2. Solo afirmaciones de fecha, plazo, decisión, estado o valor, cada una con un **asunto** (entidad + atributo).
3. Mismo asunto con valores distintos:
    - versión posterior del mismo elemento: evolución (*sustituye a*), sin pregunta;
    - dato mal registrado: corrección;
    - fuentes distintas sin relación de versión: posible contradicción; se aplica AC-11 y, si quedan al mismo nivel, se pregunta.
4. Sin respuesta, ambas quedan "en contradicción" y así aparecen en consultas e informes.

## 7. Cómo aprende de las correcciones

- Sin reentrenar: cada aclaración o rechazo se guarda y entra como contexto en las clasificaciones siguientes.
- Alias aprendidos de las correcciones.
- Propuestas rechazadas no se repiten para el mismo par de elementos.
- Ajuste de política: si un tipo de aviso se corrige con frecuencia (más del 20 % en las últimas 30 decisiones), pasa a pregunta automáticamente; el paso inverso requiere aprobación del usuario.

**Principio de mínima interrupción (AC-19):** el sistema existe para que el usuario no tenga que estar pendiente. Pregunta solo ante un bloqueo real o algo que no cuadra, y en esos casos prefiere preguntar antes que inventar. El paso automático a pregunta nunca puede llevar el promedio por encima de una pregunta por envío; si se alcanza el tope, las dudas de menor impacto quedan como propuestas visibles en el aviso.

## 8. Métricas obligatorias

Criterios de aceptación del piloto (AC-17, AC-18), medidos con al menos 100 elementos reales clasificados a mano.

| Métrica | Qué mide | Meta obligatoria |
| --- | --- | --- |
| Asignación correcta | Dimensiones y acontecimiento correctos | ≥ 90 % |
| Fecha correcta | Cuando el usuario o el documento la dan | ≥ 95 % |
| Entidades duplicadas | Nuevas que ya existían | ≤ 5 % |
| Preguntas por envío | Promedio | ≤ 1 |
| Versiones detectadas | Nuevas versiones reconocidas | ≥ 90 % |
| Contradicciones detectadas | Dentro del alcance de AC-10 | ≥ 90 % |
| Contradicciones falsas | Marcadas como contradicción sin serlo | ≤ 10 % |
| Originales modificados por clasificar | Cualquier cambio | 0 |

En ISO/IEC 25010: adecuación funcional (corrección) y usabilidad (interrupciones al usuario).

## 9. Decisiones

| Id | Decisión | Base |
| --- | --- | --- |
| DC-01 | Siete propuestas por elemento, con confianza y evidencia. | Sección 2 |
| DC-02 | Paquete compacto armado sin IA, nunca el espacio completo. | Sección 3 |
| DC-03 | Reutilizar antes de crear: exacta, alias, entidad nueva, dimensión nueva. | Sección 5 |
| DC-04 | Jerarquía en lugar de duplicar; señal con más de 8 dimensiones; revisión del catálogo a pedido. | Sección 5 |
| DC-05 | Versiones por tipo, título, entidades y contenido parecido; pregunta salvo que el usuario lo diga. | Sección 6 |
| DC-06 | Contradicciones por asunto, solo con solapamiento. | AC-10, 7.2 |
| DC-07 | Aprende por correcciones guardadas; más prudente solo, menos prudente con aprobación. | Sección 7 |
| DC-08 | Mínima interrupción: preguntar solo ante bloqueos o lo que no cuadra; tope de una pregunta por envío. | AC-19 |
| DC-09 | Métricas de la sección 8 obligatorias. | AC-17, AC-18 |
