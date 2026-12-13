# Organizar, parte 2B: preguntas y correcciones — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, con TDD.

**Meta:** ante la duda, preguntar una vez y aprender la respuesta; y poder deshacer lo organizado.

**Spec:** diseño del ciclo básico (entrega 2); C05 §4 a §7; C07 §6; RQF-18, 21, 23, 41.

## Decisiones

- **Qué se pregunta:** solo «¿X es lo mismo que Y?», cuando un nombre nuevo se parece a uno que
  existe sin ser una errata. Es el único caso en que equivocarse parte o mezcla la búsqueda.
- **Cómo se aprende (RQF-21):** «Sí» vuelve alias el nombre; «No» crea la otra entidad y mueve lo
  relacionado. La siguiente vez hay coincidencia exacta: no hace falta otra memoria.
- **Una pregunta por envío** (AC-19): la primera va con el aviso; las demás, en `/pendientes`.
- **Recordatorio único** a los 7 días (RQF-41).
- **`/deshacer`** (RQF-23): el último envío organizado de esa persona en el espacio actual. Las
  relaciones quedan rechazadas, título y fecha vuelven al nombre y al día de envío, y el valor
  anterior queda en un evento. Pide confirmación.
- Responder citando un mensaje (RQF-42) y contestar escribiendo van en la 2D, con la intención.

## Tareas

| N.º | Entrega | Archivos |
| --- | --- | --- |
| 1 | Guardar la pregunta al organizar (migración 0011) | `dominio/organizacion.py`, `puertos/`, `adaptadores/postgres/organizacion.py` |
| 2 | Responder, listar, deshacer y recordar en la base | `adaptadores/postgres/preguntas.py`, `puertos/preguntas.py` |
| 3 | Botones, `/pendientes`, `/deshacer` y la pregunta en el aviso | `aplicacion/pantallas_preguntas.py`, `aplicacion/organizacion.py` |
| 4 | Recordatorio, extremo a extremo y PR a `dev` | `trabajadores/`, `composicion.py` |

## Review Focus

- Tocar dos veces «Sí», o un botón de un espacio ajeno.
- «No» cuando el nombre ya existe entretanto.
- Deshacer dos veces, o deshacer sin nada organizado.
- Vaciar el espacio con preguntas abiertas.
