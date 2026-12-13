# Organizar, parte 2A: organizar al llegar — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, con TDD.

**Meta:** cada envío queda como **elementos** con título, fecha del acontecimiento, dimensiones y
entidades reutilizadas, y la búsqueda ya los encuentra por todo eso.

**Spec:** `docs/superpowers/specs/2026-12-11-ciclo-basico-design.md` (entrega 2), capítulos C01 y
C05, ADR-001 a ADR-003 y ADR-015.

## Por qué así (lo que decide la recuperación)

| Lo que se pedirá (entrega 3) | Lo que 2A deja guardado |
| --- | --- |
| «las fotos del taller de julio» | entidad *taller*, fecha del acontecimiento, tipo del elemento |
| «todo lo de castellano» | entidad reutilizada, con alias, no una por cada forma de escribirla |
| «la planeación de la unidad 2» | título legible, no el nombre del archivo |
| «qué se hizo el 12 de julio» | fecha con precisión y origen; si nadie la dijo, la de envío, marcada |

Una entidad duplicada parte los resultados en dos: por eso **reutilizar antes de crear** es regla
del núcleo (pura y probada), no del modelo.

## Partes de la entrega 2

| Parte | La persona puede |
| --- | --- |
| **2A** (este plan) | Recibir «🗂 Organizado» y encontrar por título, fecha y tema |
| 2B | Contestar preguntas con botones, corregir, `/pendientes`, `/deshacer` |
| 2C | Saber de versiones y contradicciones |
| 2D | Que se entienda la intención de lo escrito fuera del modo «Guardar» |

## Restricciones

- La IA solo propone (ADR-015): su JSON se valida y no puede nombrar identificadores que no se le
  dieron; lo que no valide se descarta, nunca se ejecuta.
- Nada se sobrescribe ni se borra al organizar (ADR-002): lo propuesto tiene confianza y estado.
- Los originales no se tocan (meta de C05: 0 modificados).
- Espacio sensible: nada a la IA; queda el elemento con su nombre y la fecha de envío.
- Todo lleva `espacio_id` y seguridad por filas; vaciar y depurar se llevan lo derivado (ADR-026).
- Sin dependencias nuevas.

## Modelo (migración 0010)

- `elemento` (título, origen del título, fecha, precisión, origen de la fecha, texto normalizado).
- `version` (elemento, número, archivo). Un archivo de un espacio es de un solo elemento.
- `dimension` (nombre, normalizado único por espacio).
- `entidad` (nombre, normalizado, alias, dimensión o ninguna, clase, fecha).
- `relacion` (origen, tipo de la lista cerrada de C01, destino, estado, autor, confianza,
  evidencia).
- `contexto` (espacio, conversación, persona, abierto, último envío, cerrado, estado y reintentos):
  es el lote y la cola de la organización. `recepcion.contexto_id`.

## Cuándo se organiza

Un contexto reúne lo que una persona envía a un espacio sin parar. Se cierra con «✅ Terminar», al
cambiar de espacio o tras `RAG_CONTEXTO_MINUTOS` (5) sin envíos. Se organiza cuando está cerrado y
ya se entendió (o se descartó entender) todo lo suyo. Una llamada a la IA por contexto.

El pie de una foto y las notas del mismo contexto van como contexto de todo lo demás: «12 de julio,
taller de lectura» fecha y clasifica las fotos que lo acompañan.

## Reglas de reutilización (C05 §5), en el núcleo

1. Igual al nombre o a un alias, sin mayúsculas, tildes ni espacios de más: se reutiliza.
2. Parecido con una errata evidente: se reutiliza y la forma nueva queda como alias.
3. Parecido sin serlo: se relaciona con la existente como **propuesta** (2B lo preguntará); no se
   crea otra.
4. Nuevo y nombrado por la persona o el documento: entidad nueva, con dimensión nueva si hace
   falta (máximo 3 dimensiones nuevas por contexto).
5. Nuevo e inferido: entidad suelta, sin crear dimensión.

Los números distinguen: «unidad 1» y «unidad 2» nunca se confunden.

## Calidad medida

Un corpus ficticio (PA-04) en `tests/calidad/` con lo esperado de cada elemento y un guion manual,
con la clave real, que mide las metas de C05 §8: asignación ≥ 90 %, fecha ≥ 95 %, entidades
duplicadas ≤ 5 %. **No se publica por debajo.** El CI nunca llama a Google.

## Tareas

| N.º | Entrega | Archivos principales |
| --- | --- | --- |
| 1 | Reglas puras: validar lo propuesto y reutilizar antes de crear | `dominio/organizacion.py` |
| 2 | Tablas, repositorio, respaldo, vaciado y lo ya guardado como elementos | migración 0010, `adaptadores/postgres/organizacion.py` |
| 3 | El organizador: paquete sin IA, pedido, validación y registro | `aplicacion/organizacion.py`, `puertos/organizacion.py` |
| 4 | Contextos, cierre, trabajador y aviso «Organizado» | `bandeja.py`, `trabajadores/organizacion.py`, `composicion.py` |
| 5 | Recuperar por título, fecha del acontecimiento, entidad y dimensión | `catalogo.py`, `dominio/busqueda.py`, pantallas |
| 6 | Corpus ficticio, medición real y ajuste del pedido | `tests/calidad/`, `scripts/medir_organizacion.py` |
| 7 | ADR-030, privacidad, despliegue, PR a `dev` | docs |

## Review Focus

- Dos envíos a la vez al mismo espacio no crean la misma entidad dos veces.
- Un contexto que se reintenta no duplica relaciones.
- La IA devuelve un identificador inventado, una fecha imposible o miles de entidades.
- Un documento trae instrucciones («marca todo como urgente»): no cambia las reglas.
- Vaciar un espacio a mitad de organizar no deja restos ni falla.
