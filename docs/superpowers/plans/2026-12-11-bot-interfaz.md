# Interfaz del bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** el bot se maneja con botones, deja ver y recuperar archivos y elegir copias.

**Architecture:** `aplicacion/recepcion` autoriza y reparte; `aplicacion/pantallas` arma cada pantalla;
`trabajadores/conservacion` mantiene un aviso por tanda. Telegram solo traduce.

**Spec:** docs/superpowers/specs/2026-12-11-bot-interfaz-design.md

## Global Constraints

- Cada botón y orden comprueban persona y permiso; un desconocido no recibe nada.
- Datos de un espacio solo dentro de `en_espacio`. El token no aparece en errores ni registros.
- «Guardado» solo cuando las copias están verificadas; si no se puede avisar, la tarea se repite.

## Review Focus

- Botón tocado por alguien revocado o por un miembro sin permiso (Task 1).
- Identificador de archivo de otro espacio en un botón (Task 2).
- Álbum que llega en paralelo: un solo aviso (Task 2).
- Recuperar un archivo no bloquea la respuesta a Telegram (Task 3).

### Task 1: pantallas, roles y propósito (`dominio`, `puertos`, `aplicacion`)
### Task 2: base (migración 0005, catálogo, tandas, copias por espacio) y trabajador
### Task 3: Telegram (botones, archivos, perfil), composición y extremo a extremo
