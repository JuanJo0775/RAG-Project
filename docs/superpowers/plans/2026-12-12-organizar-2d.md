# Organizar, parte 2D: intención y correcciones — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, con TDD.

**Meta:** corregir respondiendo a un mensaje y que la corrección se recuerde.

**Spec:** RQF-05, RQF-21, RQF-41, RQF-42; C05 §7; C07 §6.

## Decisiones

- La intención sale de la forma del mensaje, no de la IA: en «Guardar» o con adjunto, incorporar;
  botón o respuesta a una pregunta, responder; respuesta a un mensaje sobre algo guardado,
  corregir; orden o botón del menú, instruir; el resto, consultar.
- Se puede citar el aviso de «Organizado», un archivo entregado o el propio envío.
- La IA solo traduce la corrección a cambios; aplicarlos es del núcleo, con autor «usuario».
  En un espacio sensible solo valen «título: …» y «fecha: …».
- Las diez últimas correcciones van en el siguiente pedido de organizar.

## Tareas

| N.º | Entrega | Archivos |
| --- | --- | --- |
| 1 | Leer correcciones y «sí/no» | `dominio/correccion.py` |
| 2 | `responde_a`, id del archivo entregado, migración 0013 | adaptadores |
| 3 | Pantalla de corrección y enlaces | `aplicacion/` |
| 4 | Extremo a extremo, ADR-032, PR | |

## Review Focus

- Una respuesta a un mensaje ajeno al espacio no toca nada.
- «no, era de julio» es una corrección, no un «no».
- Una corrección que la IA no entiende no cambia nada y lo dice.
