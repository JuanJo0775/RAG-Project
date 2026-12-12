# Experiencia del chat (Entrega 2C) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que el bot se vea y se sienta guiado: formato, un mensaje que se edita, barras de uso, introducción para personas nuevas, reparto automático al crear espacios, limpiar chat y teclado numérico para el código del autenticador.

**Architecture:** formato HTML de Telegram detrás del puerto `Canal` (funciones puras en `dominio`); un helper de respuesta compartido por las pantallas edita o envía; el teclado numérico guarda los dígitos en `sesion.pendiente` (servidor) y reutiliza la validación actual de Control; el reparto de espacio es una función pura de `dominio` y una transacción en `sistema.py`.

**Tech Stack:** Python 3.14 (`uv run python -m …`), FastAPI/httpx, psycopg 3, PostgreSQL local (`pg encender` / `Stop-Service postgresql-x64-18`), pytest sin pytest-asyncio (`asyncio.run`, `ejecutar()` en integración).

**Spec:** `docs/superpowers/specs/2026-12-11-experiencia-del-chat-design.md`

## Global Constraints

- Arquitectura por puertos: `dominio → puertos → aplicacion → adaptadores/trabajadores` (`tests/unit/test_arquitectura.py`). Nombres del dominio en español (`docs/context/glossary.md`).
- Cada prueba de un requisito nombra su identificador `RQF-xx`/`RNF-xx` en el nombre (PA-01); aquí RQF-62 (entrada de personas), RQF-63 (acceso), RQF-66 (espacios) y RNF-45 (código no queda en el chat).
- Comandos: `uv run python -m pytest|ruff|mypy`; integración con `uv run --env-file .env python -m pytest`. `ruff format .`, `ruff check --fix .`, `mypy` en verde; `node .harness/bin/harness.mjs verify` antes de dar algo por hecho. Sin dependencias nuevas.
- PostgreSQL local solo mientras se prueba; al terminar `Stop-Service postgresql-x64-18`. Nunca leer ni imprimir `.env`.
- Repo público: sin datos reales; textos y nombres de prueba ficticios.
- Rama `feat/experiencia-chat` desde `dev`; dos PR a `dev` (squash) con `calidad`, `imagen` y Sonar en verde. Nada a `main` sin que se pida.
- Los datos de un espacio solo dentro de `en_espacio`; lo que cruza espacios, solo `adaptadores/postgres/sistema.py` (ADR-020). Nunca armar SQL con datos.
- Todo texto de una persona (nombres, nombres de espacio) pasa por `esc()` antes de ir en un mensaje con formato.

## Review Focus

- Nombre de espacio con `<`, `&` o comillas: el mensaje se envía y se ve literal (Task 1).
- Editar un mensaje viejo o idéntico que Telegram rechaza: cae a enviar uno nuevo, sin perder el menú (Task 2).
- Limpiar chat con menos de 100 mensajes o con ids ya borrados: no falla y siempre deja el menú (Task 4).
- Teclado numérico: sexto dígito valida solo; ⌫ en vacío no rompe; dos toques casi a la vez no pasan de 6 dígitos; cinco fallos bloquean 24 h como hoy (Task 5).
- Reparto: nunca baja un espacio por debajo de lo ocupado ni de lo reservado; si no hay de dónde liberar lo dice; dos creaciones a la vez no pasan de la asignación (Task 7).
- Introducción repetida con `/start` no crea otro espacio ni cambia tamaños (Task 6).

---

## PR 1 — «forma»

### Task 1: Formato HTML, `esc` y barras de uso

**Files:**
- Create: `src/rag/dominio/formato.py`, `tests/unit/test_formato.py`
- Modify: `src/rag/adaptadores/telegram.py` (`enviar`/`editar` con `parse_mode`), `tests/unit/test_telegram.py` (o el archivo de pruebas del adaptador que ya exista)
- Modify (textos con título en negrita): `src/rag/aplicacion/pantallas.py` (`_estado`, `_ajustes`, `_personas`), `src/rag/aplicacion/pantallas_espacios.py` (lista)

**Interfaces:**
- Produces: `esc(texto: str) -> str`; `negrita(texto: str) -> str` (escapa y envuelve en `<b>`); `codigo(texto: str) -> str` (`<code>`); `barra(ocupado: int, tamano: int, ancho: int = 10) -> str` (🟩 llenos, ⬜ vacíos, 🟥 si ocupado ≥ 90 %; `tamano <= 0` → todo vacío; nunca más de `ancho`).

- [ ] **Step 1: Pruebas que fallan** en `tests/unit/test_formato.py`: `test_rqf66_esc_neutraliza_etiquetas_y_ampersands` (`esc('<b>&"x"')` no contiene `<` ni `&` sin escapar y se lee igual dentro de un `<b>`), `test_rqf66_barra_cuantos_llenos` (0 %, 50 %, 100 %, `tamano=0`, ocupado > tamano), `test_rqf66_barra_se_pone_roja_desde_90` (`🟥` presente a 90 % y 100 %, no a 89 %). En el adaptador: `test_el_mensaje_sale_con_parse_mode_html` (con `httpx.MockTransport` el cuerpo de `sendMessage` y `editMessageText` lleva `"parse_mode": "HTML"`).
- [ ] **Step 2: Correr.** `uv run python -m pytest tests/unit/test_formato.py -q --no-cov` — Expected: FAIL (módulo inexistente).
- [ ] **Step 3: Implementar** `dominio/formato.py` (usar `html.escape(texto, quote=False)`); en `CanalTelegram.enviar/editar` agregar `"parse_mode": "HTML"` al cuerpo; documentar en `puertos/canal.py` que el texto admite `<b> <i> <code> <blockquote>`. Poner `negrita()` en los títulos de Estado/Ajustes/Personas/Espacios y `esc()` en nombres de personas y espacios en esos textos.
- [ ] **Step 4: Correr** la suite unitaria completa: `uv run python -m pytest tests/unit -q --no-cov`. Expected: PASS (las pruebas que miran subcadenas visibles siguen valiendo; ajustar solo las que comparaban un texto exacto).
- [ ] **Step 5: Commit** `feat: formato HTML, esc y barras de uso (RQF-66)`.

### Task 2: Un mensaje que se edita

**Files:**
- Create: `src/rag/aplicacion/respuesta.py`, `tests/unit/test_respuesta.py`
- Modify: `src/rag/aplicacion/pantallas.py`, `pantallas_espacios.py`, `pantallas_control.py` (sus `_decir`)

**Interfaces:**
- Produces: `async def responder(canal: Canal, mensaje: Mensaje, texto: str, botones: Filas = (), menu: Menu = ()) -> None`: si `mensaje.toque` y `not menu`, edita `mensaje.id` con `canal.editar`; si el canal falla (`ErrorDeCanal`) o hay `menu`, envía uno nuevo con `canal.enviar`. Los tres `_decir` existentes delegan en ella.

- [ ] **Step 1: Pruebas que fallan:** `test_rqf66_un_toque_edita_el_mensaje_del_toque` (el `CanalFalso` registra `editados` con `(conversacion, texto)` y no `enviados`), `test_rqf66_un_texto_envia_uno_nuevo`, `test_rqf66_si_editar_falla_se_envia_uno_nuevo` (agregar `no_edita` al `CanalFalso`), `test_rqf66_con_menu_siempre_se_envia` (el teclado de abajo solo se cambia enviando).
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** `responder` y hacer que los tres `_decir` la usen. Ajustar las pruebas que contaban `enviados` tras un toque a mirar `editados`.
- [ ] **Step 4: Correr** `uv run python -m pytest tests/unit -q --no-cov`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: los botones editan el mismo mensaje (RQF-66)`.

### Task 3: Barras en Estado y Espacios, «escribiendo…» y perfil del bot

**Files:**
- Modify: `src/rag/puertos/canal.py` (`escribiendo`), `src/rag/adaptadores/telegram.py` (`sendChatAction`, `DESCRIPCION`, `ORDENES`), `src/rag/aplicacion/pantallas.py` (`_estado`), `pantallas_espacios.py` (`lista`), `src/rag/aplicacion/recepcion.py` (indicar «escribiendo» al admitir adjuntos), `tests/unit/dobles_canal.py`
- Test: `tests/unit/test_recepcion.py`, `tests/unit/test_espacios.py`, adaptador

**Interfaces:**
- Produces: `Canal.escribiendo(conversacion: str) -> None` (no levanta: cualquier `ErrorDeCanal` se ignora dentro del adaptador). `ORDENES` incluye `("limpiar", "Limpiar el chat")`.

- [ ] **Step 1: Pruebas que fallan:** `test_rqf66_estado_muestra_la_barra_de_uso` (con ocupado 1 GB de 5 GB aparece `🟩⬜`), `test_rqf66_cada_espacio_de_la_lista_trae_su_barra`, `test_recibir_un_archivo_marca_escribiendo` (`canal.acciones == [ADMIN]`), `test_las_ordenes_incluyen_limpiar`.
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** `escribiendo` (`sendChatAction` con `{"chat_id", "action": "typing"}`), barras con `barra()` en Estado y lista de Espacios, llamar a `escribiendo` antes de procesar adjuntos, y textos de `DESCRIPCION`/órdenes.
- [ ] **Step 4: Correr** unitarias. Expected: PASS.
- [ ] **Step 5: Commit** `feat: barras de uso, indicador escribiendo y perfil del bot (RQF-66)`.

### Task 4: 🧹 Limpiar chat

**Files:**
- Modify: `src/rag/puertos/canal.py` (`borrar_varios`), `src/rag/adaptadores/telegram.py` (`deleteMessages`), `src/rag/aplicacion/pantallas.py` (botón en Ajustes, `/limpiar`, `limpiar`/`limpiar_si`), `tests/unit/dobles_canal.py`
- Test: `tests/unit/test_recepcion.py`, adaptador

**Interfaces:**
- Produces: `Canal.borrar_varios(conversacion: str, ids: Sequence[int]) -> None` (hasta 100 por llamada; `ErrorDeCanal` si Telegram falla). Pantalla: botón `limpiar` → aviso («Borro los mensajes de las últimas 48 h; no toca tus archivos») con `limpiar_si`; al confirmar borra hasta 5 lotes de 100 ids por debajo de `int(mensaje.id)` (el propio incluido), ignora los lotes que fallen y envía un mensaje nuevo con el menú.

- [ ] **Step 1: Pruebas que fallan:** `test_rqf66_limpiar_pide_confirmacion_y_avisa_el_limite` (botón `limpiar_si`, texto menciona 48), `test_rqf66_limpiar_borra_los_ids_anteriores_en_lotes` (con `mensaje.id = 250`: los lotes cubren 250 hacia abajo, 100 por lote, ninguno con más de 100, ninguno con id < 1), `test_rqf66_limpiar_siempre_deja_el_menu` (aunque `borrar_varios` falle, el último mensaje trae el menú), `test_rqf66_limpiar_no_toca_archivos` (el catálogo sigue igual), `test_el_comando_limpiar_funciona_como_el_boton`.
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** según Interfaces; el adaptador usa `deleteMessages` con `message_ids`. La orden `/limpiar` entra por `texto()` como las demás.
- [ ] **Step 4: Correr** unitarias. Expected: PASS.
- [ ] **Step 5: Commit** `feat: limpiar chat (RQF-66)`.

### Task 5: Teclado numérico para el código del autenticador

**Files:**
- Create: `src/rag/dominio/teclado.py`, `tests/unit/test_teclado.py`
- Modify: `src/rag/aplicacion/control.py`, `src/rag/aplicacion/pantallas.py` (callbacks `pin:`), `src/rag/puertos/sesiones.py`, `src/rag/adaptadores/postgres/sesiones.py`, `tests/unit/dobles_canal.py` (`SesionesFalsas`), `tests/unit/test_control.py`, `tests/integracion/test_sesiones_pg.py`

**Interfaces:**
- Produces (dominio): `LARGO = 6`; `mascara(digitos: str) -> str` → `🔒 ● ● ○ ○ ○ ○`; `teclas() -> Filas` con botones `pin:1`…`pin:9`, `pin:b` (⌫), `pin:0`, `pin:x` (✖), más `pin:r` («Usar código de respaldo»).
- Produces (puertos): `Sesiones.teclear(usuario_id: UUID, tecla: str) -> str | None` — aplica `0-9` (hasta `LARGO`) o `b` sobre los dígitos guardados en el servidor y devuelve los dígitos actuales, o `None` si la persona no estaba esperando un código; `x` cancela. Los dígitos viven en `sesion.pendiente` como `codigo:<dígitos>`; `esperando_codigo` sigue siendo verdadero para `codigo` y `codigo:*`.
- Produces (aplicación): `Control.tecla(persona, mensaje, tecla)`: edita el mismo mensaje con la máscara; al completar `LARGO` dígitos valida con la misma lógica de `codigo()` (TOTP) y edita a «✅ Control abierto» o «❌ Código incorrecto» (sin teclado); `pin:r` pasa a pedir un código escrito y el mensaje escrito se sigue borrando como hoy.

- [ ] **Step 1: Pruebas que fallan:** unitarias de dominio `test_rnf45_mascara_cuenta_los_digitos`, `test_rnf45_teclas_trae_diez_digitos_borrar_y_cancelar`; en `test_control.py`: `test_rnf45_el_codigo_por_teclado_abre_control_sin_dejar_mensajes_con_digitos` (seis toques válidos → Control abierto; ningún mensaje enviado contiene los dígitos), `test_rnf45_un_codigo_malo_por_teclado_cuenta_como_fallo_y_al_quinto_bloquea`, `test_rnf45_borrar_en_vacio_no_rompe_y_el_septimo_toque_se_ignora`, `test_rnf45_el_teclado_solo_responde_a_la_administracion` (otra persona: ni una respuesta), `test_rnf45_escribir_el_codigo_sigue_funcionando`. Integración: `test_rnf45_teclear_guarda_y_devuelve_los_digitos_en_el_servidor` (dos `teclear` concurrentes con `asyncio.gather` nunca pasan de `LARGO`).
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar.** `teclear` en una sola sentencia SQL atómica (actualiza `pendiente` y devuelve el nuevo valor) para que dos toques casi a la vez no pasen de 6. `_pedir_codigo` envía la máscara con `teclas()`; el resto de validación, bloqueo y sesión de 15 min se reutiliza de `codigo()` extrayendo la parte que valida un texto a un método común.
- [ ] **Step 4: Correr** unitarias e integración de sesiones: `uv run --env-file .env python -m pytest tests/unit tests/integracion/test_sesiones_pg.py -q --no-cov`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: teclado numérico para el código del autenticador (RNF-45)`; luego `harness verify`, suite completa, push de `feat/experiencia-chat`, PR 1 a `dev`, esperar `calidad`/`imagen`/Sonar, squash; la rama del PR 2 sale de `dev` actualizado.

---

## PR 2 — «espacios»

### Task 6: Introducción de la persona nueva y primer espacio con toda su nube

**Files:**
- Create: `src/rag/adaptadores/postgres/migraciones/versions/0008_introduccion.py`
- Modify: `src/rag/aplicacion/pantallas.py` (`bienvenida`), `src/rag/aplicacion/pantallas_espacios.py` (pasos de la introducción), `src/rag/puertos/espacios.py` (`renombrar`, `introduccion_vista`, `marcar_introduccion`), `src/rag/adaptadores/postgres/espacios.py`, `sistema.py`, `src/rag/adaptadores/postgres/respaldo.py` (si la columna lo exige), fakes
- Test: `tests/unit/test_espacios.py`, `tests/integracion/test_espacios_pg.py`, `tests/integracion/test_espacios_esquema.py`

**Interfaces:**
- Produces: columna `usuario.introduccion_vista boolean NOT NULL DEFAULT false` (las personas que ya existen se marcan `true` en la migración); `Espacios.renombrar(persona: Persona, nombre: str) -> None` (solo el dueño; recorta a `MAXIMO_NOMBRE`; deja evento `renombrar`); `Espacios.introduccion_vista(usuario_id: UUID) -> bool`; `Espacios.marcar_introduccion(usuario_id: UUID) -> None`. Callbacks `intro:2`, `intro:nombre` («Usar “Mi espacio”»), `intro:no` («Ahora no»).
- Flujo: tras `canjear_persona` y en `/start` cuando `introduccion_vista` es falso: (1) bienvenida corta con «Siguiente»; (2) «Tienes <b>X GB</b> de nube» (de `cupo().asignacion`) y pide el nombre del primer espacio (texto libre o `intro:nombre`); (3) `renombrar`, `marcar_introduccion` y tarjeta con nombre, tamaño, barra y cómo enviar el primer archivo. `/start` ya visto repite la ayuda sin crear nada.

- [ ] **Step 1: Pruebas que fallan:** `test_rqf62_la_persona_nueva_recibe_la_introduccion_en_pasos` (los tres mensajes, el segundo menciona sus GB), `test_rqf62_el_primer_espacio_se_renombra_y_conserva_toda_la_nube` (tamaño del espacio == asignación tras renombrar), `test_rqf62_ahora_no_marca_la_introduccion_como_vista`, `test_rqf62_start_repetido_no_cambia_espacios_ni_tamanos`, `test_rqf62_un_nombre_con_simbolos_se_muestra_literal` (`<b>x&y`). Integración: `test_rqf62_renombrar_solo_lo_hace_el_dueno_y_deja_evento`, y en esquema que la columna existe con las personas previas en `true`.
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** migración (reversible), puertos, adaptador (`renombrar` dentro de `en_espacio`; los demás por `sistema.py`), pantallas según Flujo; respaldo: si `respaldo.TABLAS` no cubre columnas, la prueba de respaldo existente debe seguir pasando.
- [ ] **Step 4: Correr** `uv run --env-file .env python -m pytest tests/unit tests/integracion/test_espacios_pg.py tests/integracion/test_espacios_esquema.py tests/integracion/test_respaldo.py -q --no-cov`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: introducción guiada y primer espacio (RQF-62)`.

### Task 7: Crear otro espacio con reparto automático

**Files:**
- Modify: `src/rag/dominio/espacios.py` (`plan_de_reparto`), `src/rag/puertos/espacios.py` (`vista_previa`, `crear_con_reparto`), `src/rag/adaptadores/postgres/sistema.py`, `espacios.py`, `src/rag/aplicacion/pantallas_espacios.py`, fakes
- Test: `tests/unit/test_espacios_reglas.py`, `tests/unit/test_espacios.py`, `tests/integracion/test_espacios_pg.py`

**Interfaces:**
- Produces (dominio): `@dataclass(frozen=True) Reparto: antes: tuple[tuple[UUID, str, int], ...]; despues: tuple[tuple[UUID, str, int], ...]; nuevo: int` y `plan_de_reparto(espacios: Sequence[tuple[UUID, str, int, int]], asignacion: int, nuevo: int) -> Reparto | None` — `espacios` son `(id, nombre, tamano, piso)` con `piso` = ocupado + reservado; si cabe sin tocar nada, `despues == antes`; si no, reduce el de más holgura (`tamano - piso`) lo justo y nunca bajo su piso; `None` si no hay de dónde liberar.
- Produces (puertos): `Espacios.vista_previa(persona: Persona, tamano_bytes: int) -> Reparto | None`; `Espacios.crear_con_reparto(persona: Persona, nombre: str, tamano_bytes: int) -> UUID` (una transacción: bloquea al usuario, recalcula el plan con datos frescos, reduce y crea; `LimiteExcedido("asignacion")` si ya no hay de dónde liberar, `LimiteExcedido("espacios")` si pasó el máximo).
- Pantalla: ➕ Nuevo espacio → tamaño (opciones acotadas a lo que se puede liberar) → nombre → vista previa «Personal 5 GB → 3 GB · Trabajo 2 GB (nuevo)» con barras → «Confirmar»/«Cancelar». Sin nada que liberar: dice por qué y ofrece 🗑 Borrar o 🧹 Vaciar.

- [ ] **Step 1: Pruebas que fallan:** de reglas: `test_rqf66_el_plan_no_toca_nada_si_cabe`, `test_rqf66_el_plan_reduce_el_de_mas_holgura_lo_justo`, `test_rqf66_el_plan_nunca_baja_de_lo_ocupado`, `test_rqf66_el_plan_es_none_si_no_hay_de_donde_liberar`; de pantalla: `test_rqf66_crear_otro_espacio_muestra_el_antes_y_el_despues_y_pide_confirmar` (nada cambia antes de confirmar), `test_rqf66_sin_holgura_ofrece_borrar_o_vaciar`; de integración: `test_rqf66_crear_con_reparto_reduce_y_crea_en_una_transaccion`, `test_rqf66_dos_creaciones_a_la_vez_no_pasan_de_la_asignacion` (`asyncio.gather`, una de las dos falla), `test_rqf66_no_reduce_por_debajo_de_lo_guardado` (con un archivo guardado).
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** plan puro, `sistema.crear_espacio_con_reparto` reutilizando `_bloquear_usuario` y los pisos de `copia` + `tarea.reservado` por espacio, `EspaciosPostgres` y la pantalla con `barra()` y `esc()`.
- [ ] **Step 4: Correr** las mismas rutas del paso 1 más `tests/unit`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: crear espacios con reparto automático (RQF-66)`.

### Task 8: ADR, documentación, extremo a extremo y cierre

**Files:**
- Create: `docs/adr/ADR-027-experiencia-del-chat.md`, `tests/integracion/test_extremo_a_extremo_2c.py`
- Modify: `docs/adr/README.md` (fila), `docs/despliegue.md` (sección «Cómo se ve el bot»: formato, limpiar chat y su límite de 48 h, teclado numérico)

**Interfaces:**
- Consumes: todo lo anterior. ADR-027: decisión (formato HTML en el puerto, dígitos del teclado en el servidor, limpiar chat por rangos sin guardar ids, reducción automática con confirmación); descartadas: Mini App (por ahora), guardar ids de mensajes, dígitos en el `callback_data`; consecuencias: límite de 48 h de Telegram; textos con etiquetas.

- [ ] **Step 1: Prueba extremo a extremo** (cuentas tipo carpeta, Telegram simulado, como `test_extremo_a_extremo_2a.py`; esperar siempre el mensaje anterior antes de enviar el siguiente porque el webhook procesa en segundo plano): `test_rqf62_una_persona_nueva_recorre_la_introduccion_crea_un_segundo_espacio_y_limpia_el_chat` (introducción, primer espacio con los 5 GB, segundo espacio con reducción y vista previa, 🧹 Limpiar chat con el menú al final) y `test_rnf45_el_administrador_abre_control_con_el_teclado_numerico` (ningún mensaje del chat contiene los seis dígitos).
- [ ] **Step 2: Correr.** Expected: FAIL antes de ajustar detalles; después PASS.
- [ ] **Step 3: ADR-027, README y despliegue.**
- [ ] **Step 4: Verificación completa:** `node .harness/bin/harness.mjs verify` y `uv run --env-file .env python -m pytest -q` (con cobertura). Expected: verify pasa; suite en verde; cobertura nueva ≥ 80 %.
- [ ] **Step 5: Commit** `feat: ADR-027, documentación y cierre de la Entrega 2C`; push, PR 2 a `dev`, esperar `calidad`/`imagen`/Sonar, squash; apagar PostgreSQL local y comprobar que no queden procesos propios.
