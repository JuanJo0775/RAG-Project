# Organizar, parte 2C: versiones y contradicciones — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, con TDD.

**Meta:** saber cuál documento es el vigente y avisar cuando dos fuentes dicen cosas distintas.

**Spec:** C05 §6; AC-05, AC-10, AC-11; RQF-19, RQF-20.

## Decisiones

- **Versiones, sin IA:** solo documentos; mismo título o nombre al quitar marcas («v2», «final»,
  «corregida») y alguna entidad en común. Si la persona lo dijo, se registra; si no, se pregunta.
  Se guarda como relación *es versión de* (ADR-002): nada se mueve ni se borra.
- **Contradicciones:** la IA extrae datos que pueden cambiar (fecha, plazo, decisión, estado,
  valor) con su asunto; comparar es del núcleo y solo entre elementos con una entidad común.
- **Autoridad (AC-11):** lo que dijo la persona vale sobre el documento, sin preguntar. Entre
  iguales se pregunta: «el nuevo» o «el anterior». Sin respuesta, ambos quedan en contradicción.
- Versión nueva del mismo documento: el dato cambia sin preguntar (evolución).

## Tareas

| N.º | Entrega | Archivos |
| --- | --- | --- |
| 1 | Reglas puras de comparación | `dominio/evolucion.py` |
| 2 | Migración 0012 y persistencia, también al responder y deshacer | `adaptadores/postgres/` |
| 3 | Pedido con datos, preguntas y avisos | `aplicacion/` |
| 4 | «Versión anterior» al listar y entregar; extremo a extremo; PR | `catalogo.py`, pantallas |

## Review Focus

- Dos fotos del mismo acontecimiento nunca son versiones; «unidad 1» y «unidad 2» tampoco.
- El mismo dato escrito de dos formas no es contradicción.
- Deshacer el envío nuevo devuelve la vigencia al anterior.
