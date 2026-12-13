# ADR-031: Versiones y contradicciones las decide el núcleo

**Fecha:** 2026-12-12. **Estado:** aceptada.

## Contexto

C05 §6, AC-10 y AC-11: hay que saber qué documento es el vigente y avisar cuando dos fuentes
dicen cosas distintas, sin borrar nada y sin molestar más de lo necesario.

## Decisión

- La IA solo extrae los datos que pueden cambiar (asunto, atributo, valor). Compararlos, y decidir
  quién vale, es del dominio (ADR-015).
- Versión: solo documentos con el mismo nombre sin marcas («v2», «final») y algún tema en común.
  Si la persona lo dijo se registra; si no, se pregunta. Es una relación `es_version_de` (ADR-002).
- Lo dicho por la persona vale sobre un documento sin preguntar. Entre iguales se pregunta y,
  mientras tanto, ambos quedan `en_contradiccion`.
- Nada se borra: el dato anterior queda `sustituida` o `descartada` y `/deshacer` lo devuelve.

## Consecuencias

- Dos documentos muy distintos en el nombre no se relacionan solos; queda para la búsqueda.
- El registro lee lo vigente de todo el espacio en cada envío; con miles de documentos habrá que
  filtrar por los temas del envío.
