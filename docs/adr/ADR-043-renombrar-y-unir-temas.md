# ADR-043: Renombrar un tema, y unirlo con otro

**Fecha:** 2026-12-13. **Estado:** aceptada. Aplica C05 §5.

## Contexto

Un tema mal escrito o repetido solo se corregía archivo por archivo.

## Decisión

- Desde la lista del tema se escribe el nombre nuevo. El nombre de antes queda como alias, así lo que
  llegue con él sigue cayendo en el mismo tema.
- Si otro tema ya se llama así, se pregunta y solo con el sí se unen: las relaciones pasan al que
  queda y el otro desaparece.
- Lo puede hacer cualquier persona del espacio (corregir, DS-02).
- Lo ejecuta el rol del sistema, porque también mueve lo de archivos que están en la papelera.

## Consecuencias

Unir no se deshace solo; queda anotado en `evento`.
