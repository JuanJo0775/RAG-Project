# Espacios de trabajo, entrega 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** cada persona tiene una asignación de nube repartida en espacios aislados con cuota y tipos; la administración entra a Control solo con un código de app autenticadora.

**Architecture:** reglas puras de cuota, tipos y TOTP en `dominio`; puertos nuevos `Espacios`, `Administracion`, `SegundoPaso`, `Sesiones`; adaptadores PostgreSQL; pantallas en `aplicacion` (una clase por área, `Pantallas` solo reparte). La cuota se reserva en la misma transacción que crea la tarea, con bloqueo de la fila del espacio.

**Tech Stack:** el existente (Python 3.14, psycopg, Alembic solo para migrar, Starlette, httpx). **Sin dependencias nuevas**: TOTP con `hmac`, PIN fuera de esta entrega, tipos con `zipfile` y bytes.

**Spec:** `docs/superpowers/specs/2026-12-11-espacios-bot-design.md`, que obedece a `docs/SGI-AMP-002_workspaces-autenticacion.md` (manda), ADR-024 y ADR-025; reglas de cuota y avisos de `docs/SGI-AMP-001_espacios-politicas.md` §3.2, §3.3 y §4.1.

## Global Constraints

- Valores por defecto: asignación 5 GB (`5 * 10**9`), 2 espacios, 3 personas por compartido (con el dueño), tipos todos, tamaño máximo 50 MB sin pasar de `LIMITE_DEL_CANAL = 20 * 1024 * 1024`, puede elegir 2 copias.
- Video nunca se admite (AC-13). El tipo real se reconoce por contenido; `.pdf` con otro contenido se rechaza.
- La cuota mide espacio físico: `tamaño × copias`. Avisos únicos al 80 % y 95 %; al 100 % se rechazan archivos pero texto y consultas siguen.
- Control: TOTP (RFC 6238, 6 dígitos, 30 s, ventana ±1), sesión 15 min sin actividad, 5 fallos bloquean 24 h y avisan, 10 códigos de respaldo de un uso guardados como huella, un código no se acepta dos veces, el bot borra el mensaje del código. El secreto TOTP se guarda cifrado con la clave maestra y nunca pasa por el chat.
- Ser administración del sistema = ser el id de `RAG_ADMIN_TELEGRAM_ID`. Rol `administrador` en `membresia` = dueño del espacio; `miembro` = invitado.
- La administración **nunca** ve contenido de un espacio ajeno ni nombres de miembros ajenos (solo el número).
- Datos de un espacio solo dentro de `en_espacio`; tablas sin espacio solo por `adaptadores/postgres/sistema.py` (ADR-020). Nunca SQL armado con datos. El token y los secretos no aparecen en errores ni registros.
- Cada prueba nombra su RQF/RNF (PA-01). Comandos: `uv run python -m pytest|ruff|mypy`; base local con `Start-Service postgresql-x64-18` y `Stop-Service` al terminar. Verificación final: `node .harness/bin/harness.mjs verify`.
- Un solo callback por prefijo: `esp:` (espacios del usuario), `ctl:` (Control). Datos de botón ≤ 64 bytes.

## Review Focus

1. Un dueño o miembro toca botones `ctl:` o pide órdenes de Control; también con el id de otro espacio dentro del botón (T6, T7, tres usuarios).
2. Álbum de 5 fotos de 4 MB llegando en paralelo a un espacio de 10 MB con 1 copia: se admiten 2, las demás se rechazan con motivo y el mensaje no falla (T4).
3. Código TOTP repetido, código de otro usuario, sesión de Control vencida a mitad de una acción y mensaje que no se pudo borrar (T6).
4. Quitar a un miembro: sus botones viejos no hacen nada y lo que subió queda con su autoría y en la cuota del dueño (T5).
5. Bajar el tamaño de un espacio por debajo de lo ocupado: se rechaza y no se borra nada; bajar la asignación bajo lo repartido no borra ni deja crear (T5, T7).

## File Structure

| Archivo | Responsabilidad |
| --- | --- |
| `dominio/tipos.py` (nuevo) | Reconocer la categoría real de un archivo |
| `dominio/cuota.py` (nuevo) | Física, admisión de adjuntos, umbrales de aviso, `Limites`, `Rechazo` |
| `dominio/totp.py` (nuevo) | TOTP, códigos de respaldo |
| `dominio/persona.py` | `Persona` con `sistema`; `Espacio` ampliado; `Resumen` |
| `puertos/espacios.py`, `administracion.py`, `segundo_paso.py`, `sesiones.py` (nuevos) | Contratos |
| `adaptadores/postgres/espacios.py`, `administracion.py`, `segundo_paso.py`, `sesiones.py` (nuevos) | Implementación |
| `adaptadores/postgres/migraciones/versions/0006_espacios.py` (nuevo) | Esquema y datos existentes |
| `aplicacion/pantallas_espacios.py`, `control.py` (nuevos) | Pantallas del usuario y de Control |
| `aplicacion/pantallas.py`, `recepcion.py` | Reparto y menús |
| `trabajadores/conservacion.py` | E2: tipo y tamaño reales, confirmación, avisos |
| `__main__.py`, `scripts/` | `totp-admin` |

Convenciones de prueba: dobles nuevos en `tests/unit/dobles_canal.py` (`EspaciosFalso`, `AdministracionFalsa`, `SegundoPasoFalso`, `SesionesFalsas`), y `Escena` de `test_recepcion.py` crece con `escena.alba` y `escena.miembro` además de `ADMIN`.

---

### Task 1: Reglas puras de tipos y cuota

**Files:** Create `src/rag/dominio/tipos.py`, `src/rag/dominio/cuota.py`; Test `tests/unit/test_cuota.py`; Modify `src/rag/aplicacion/recepcion.py` (importar `LIMITE_DEL_CANAL` en vez de `MAXIMO_BYTES`) y `tests/unit/test_recepcion.py`.

**Interfaces:**
- Produces: `tipos.reconocer(cabecera: bytes, nombres_zip: Sequence[str] = ()) -> str | None` con categorías `{"imagen","pdf","word","hoja","presentacion","audio","texto","zip","video"}`; `tipos.declarada(tipo: str, nombre: str) -> str | None`; `tipos.CATEGORIAS: frozenset[str]` (sin `video`).
- Produces: `cuota.LIMITE_DEL_CANAL`, `Limites(tamano_bytes: int, copias: int, tipos: frozenset[str] | None, tamano_max: int)`, `Rechazo(adjunto: Adjunto, motivo: Literal["tipo","tamano","cuota","video"])`, `fisico(tamano: int, copias: int) -> int`, `decidir(limites: Limites, ocupado: int, adjuntos: Sequence[Adjunto]) -> tuple[list[Adjunto], list[Rechazo]]`, `umbral(antes: int, despues: int, tamano: int) -> int | None`.

- [ ] **Step 1: Pruebas** (`test_cuota.py`): `test_rqf55_reconoce_por_contenido` (JPEG `FFD8FF`, PNG, PDF `%PDF`, MP3 `ID3`, texto UTF-8; `PK\x03\x04` + `["word/document.xml"]` → `word`, `xl/` → `hoja`, `ppt/` → `presentacion`, sin esos → `zip`; `ftyp`+`M4A ` → `audio`, `ftyp`+`isom` → `video`; `1A45DFA3` → `video`; `MZ` → `None`); `test_rqf55_un_pdf_que_es_ejecutable_no_es_pdf` (`declarada("documento","a.pdf") == "pdf"` pero `reconocer(b"MZ...") != "pdf"`); `test_rqf54_decidir_admite_en_orden_hasta_que_no_cabe` (10 MB físicos, 1 copia, cinco de 4 MB → 2 admitidos y 3 `Rechazo(motivo="cuota")`; con 2 copias → 1 admitido); `test_rqf54_tipo_no_permitido_y_tamano` (`tipos=frozenset({"pdf"})` rechaza imagen con `"tipo"`; archivo sobre `min(tamano_max, LIMITE_DEL_CANAL)` → `"tamano"`; video → `"video"` aun con `tipos=None`); `test_rqf57_umbral` (`umbral(79,80,100) == 80`, `(80,94,100) is None`, `(90,96,100) == 95`, `(96,99,100) is None`, `(95,40,100) is None`).
- [ ] **Step 2:** `uv run python -m pytest tests/unit/test_cuota.py -q --no-cov` → falla por módulos inexistentes.
- [ ] **Step 3:** Implementar los dos módulos. `reconocer` mira solo los primeros bytes; `texto` es UTF-8 válido sin NUL. `decidir` evalúa tipo declarado (`tipos.declarada`), tamaño y cabida (`ocupado + fisico(tamano, copias) <= tamano_bytes`), acumulando lo admitido; `declarada` devuelve `None` para tipos desconocidos, que se admiten si `tipos is None`.
- [ ] **Step 4:** Mover `MAXIMO_BYTES` → `cuota.LIMITE_DEL_CANAL` y ajustar recepción y su prueba. Correr `pytest tests/unit -q --no-cov` → verde.
- [ ] **Step 5:** `git commit -m "feat: reglas de tipos y cuota (RQF-54, RQF-55, RQF-57)"`.

### Task 2: TOTP y códigos de respaldo

**Files:** Create `src/rag/dominio/totp.py`; Test `tests/unit/test_totp.py`.

**Interfaces:**
- Produces: `nuevo_secreto() -> str` (base32, 160 bits), `codigo(secreto: str, paso: int) -> str`, `paso_de(momento: datetime) -> int` (`segundos // 30`), `verificar(secreto: str, texto: str, ahora: datetime, ultimo_paso: int) -> int | None` (devuelve el paso aceptado en ventana ±1 y mayor que `ultimo_paso`, o `None`), `uri(secreto: str, cuenta: str, emisor: str = "RAG") -> str` (`otpauth://totp/...`), `codigos_de_respaldo(cantidad: int = 10) -> list[str]` (formato `xxxxx-xxxxx`), `huella(codigo: str, clave: bytes) -> str` (HMAC-SHA256 con la clave maestra como pimienta; el adaptador de T8 la pasa).

- [ ] **Step 1: Pruebas:** `test_rnf50_vectores_rfc6238` (secreto ASCII `12345678901234567890` en base32, tiempo 59 → `287082` con 6 dígitos, 1111111109 → `081804`); `test_rnf50_no_acepta_el_mismo_paso_dos_veces`; `test_rnf50_acepta_ventana_mas_menos_uno_y_rechaza_dos`; `test_rnf49_respaldo_son_10_distintos_y_la_huella_no_es_el_codigo`; `test_uri_no_incluye_espacios`.
- [ ] **Step 2:** correr → falla. **Step 3:** Implementar con `hmac`, `hashlib`, `base64`, `secrets`; comparar con `hmac.compare_digest`. **Step 4:** correr → verde. **Step 5:** commit `feat: TOTP y códigos de respaldo (RQF-67)`.

### Task 3: Migración 0006 y respaldo

**Files:** Create `.../versions/0006_espacios.py`; Modify `src/rag/adaptadores/postgres/respaldo.py` (`TABLAS`), `tests/integracion/test_aislamiento.py`; Test `tests/integracion/test_espacios_esquema.py`.

**Interfaces:**
- Produces (esquema): `usuario` + `asignacion_bytes bigint DEFAULT 5000000000`, `max_espacios int DEFAULT 2`, `max_personas int DEFAULT 3`, `tipos text[] NULL`, `tamano_max bigint DEFAULT 52428800`, `permite_2_copias bool DEFAULT true`, y `estado` admite `pendiente|activo|suspendido|revocado`; `espacio` + `dueno_id uuid REFERENCES usuario`, `tipo text DEFAULT 'privado' CHECK (privado|compartido)`, `tamano_bytes bigint NOT NULL DEFAULT 5000000000`, `tipos text[]`, `tamano_max bigint`, `aviso_cuota smallint DEFAULT 0`; `membresia` + `alta timestamptz DEFAULT now()`, `baja timestamptz`; `tarea` + `reservado bigint DEFAULT 0` y estado `rechazada`; tablas nuevas `invitacion_persona(huella PK, emitida_por uuid, vence timestamptz, usada bool)` (sin espacio, solo `sistema.py`), `sesion(usuario_id PK, espacio_activo uuid, modo text DEFAULT 'mi_espacio', control_hasta timestamptz)`, `segundo_factor(usuario_id PK, secreto bytea, ultimo_paso bigint DEFAULT 0, respaldo text[], fallos int DEFAULT 0, bloqueado_hasta timestamptz)`; `GRANT` y seguridad por filas solo donde hay `espacio_id`.
- La reserva vive en `tarea.reservado` (físico, por tarea no `hecha` ni `rechazada`); la ocupación se calcula: `Σ archivo.tamano × nº de copia` del espacio + `Σ tarea.reservado`. No hay tabla `uso_espacio` (decisión: recalculable y sin deriva).

- [ ] **Step 1: Pruebas** (`test_espacios_esquema.py`, base real): `test_rqf62_defaults_y_estados` (usuario nuevo trae 5 GB, 2, 3; estado `pendiente` válido, `x` inválido); `test_rnf47_espacio_ajeno_invisible_con_las_tablas_nuevas` (insertar dos espacios, desde `en_espacio(a)` no se ve nada de `b` en `espacio`, `membresia`); `test_migracion_conserva_lo_existente` (aplicar 0005 → insertar un espacio con su administrador → aplicar 0006 → `dueno_id` es ese usuario, `tamano_bytes` 5 GB, `tipo` privado). `test_respaldo` existente exige `TABLAS` completa: agregar `invitacion_persona`, `sesion`, `segundo_factor`.
- [ ] **Step 2:** correr → falla. **Step 3:** Escribir la migración con `upgrade`/`downgrade`; rellenar `dueno_id` desde `membresia` con rol `administrador`. **Step 4:** `uv run --env-file .env python -m pytest tests/integracion -q --no-cov` → verde. **Step 5:** commit `feat: esquema de espacios, asignación y segundo paso`.

### Task 4: Admisión al recibir y reserva atómica (E1)

**Files:** Modify `puertos/bandeja.py`, `adaptadores/postgres/bandeja.py`, `adaptadores/postgres/sistema.py`, `aplicacion/recepcion.py`, `tests/unit/dobles_canal.py`; Test `tests/unit/test_recepcion.py`, `tests/integracion/test_recepcion_pg.py`.

**Interfaces:**
- Produces: `BandejaDeEntrada.registrar(persona: Persona, mensaje: Mensaje, adjuntos: tuple[Adjunto, ...]) -> Admision` con `Admision(nuevo: bool, admitidos: tuple[Adjunto, ...], rechazos: tuple[Rechazo, ...])` en `puertos/bandeja.py`.
- Consumes: `cuota.decidir`, `Limites`. El adaptador, dentro de `en_espacio`, hace `SELECT ... FROM espacio WHERE id = %s FOR UPDATE`, lee `Limites` (el menor entre espacio y usuario dueño para tipos y tamaño; copias del espacio o la política: 2 solo si `permite_2_copias`), calcula `ocupado`, llama a `decidir` y guarda cada admitida con `reservado = fisico(tamano, copias)`.
- Mensajes de rechazo (copia exacta): `tipo` → `"{nombre}: ese tipo de archivo no está permitido en este espacio."`; `tamano` → `"{nombre} pasa de {N} MB; no lo recibí."`; `cuota` → `"{nombre}: no cabe. Usado {u} de {t} GB."`; `video` → `"El video no se admite; no lo guardé."`.

- [ ] **Step 1: Pruebas:** `test_rqf54_el_rechazo_no_afecta_al_resto_del_mensaje` (foto admitida + exe → una tarea, un aviso); `test_rqf54_aviso_dice_motivo_y_uso`; `test_rqf56_album_en_paralelo_no_pasa_la_cuota` (integración, `asyncio.gather` de 5 mensajes de 4 MB, espacio de 10 MB, 1 copia → exactamente 2 tareas con `reservado`, nunca 3; Review Focus 2); `test_rqf56_la_reserva_cuenta_con_2_copias` (mismo caso, 2 copias → 1).
- [ ] **Step 2:** correr → falla. **Step 3:** Implementar puerto, adaptador y `Recepcion` (envía los avisos de `Admision.rechazos`; devuelve `bool(admision.admitidos)`); adaptar `BandejaDeEntradaFalsa`. **Step 4:** correr unit + integración → verde. **Step 5:** commit `feat: admisión por tipo, tamaño y cuota con reserva atómica (RQF-54, RQF-56)`.

### Task 5: E2 en el trabajador: tipo y tamaño reales, confirmación y avisos

**Files:** Modify `puertos/bandeja.py` (`ColaDeTareas.rechazar(tarea, motivo) -> None`, `ColaDeTareas.uso(tarea) -> Uso` con `Uso(ocupado: int, tamano: int, aviso: int)` y `ColaDeTareas.anotar_umbral(tarea, umbral: int) -> None`), `adaptadores/postgres/bandeja.py`, `trabajadores/conservacion.py`, `tests/unit/test_trabajador.py`; Test `tests/unit/test_trabajador.py`, `tests/integracion/test_recepcion_pg.py`.

**Interfaces:**
- Consumes: `tipos.reconocer`, `cuota.umbral`, `Tarea.copias`. El trabajador lee la cabecera (4 KB) del temporal y, si `zipfile.is_zipfile`, los nombres internos.
- Produces: cuando el tipo real no coincide con el permitido (o es `video`) o el tamaño real pasa el máximo: `cola.rechazar`, el temporal se borra, la reserva se libera y el aviso de la tanda dice `"{nombre}: no coincide con su tipo; no lo guardé."`. Tras `terminar`, si `umbral(...)` da 80 o 95 y `uso.aviso < umbral`, un solo mensaje `"⚠️ Tu espacio va por el {umbral} % ({u} de {t} GB)."` y `anotar_umbral`; si baja de 80, `aviso` vuelve a 0.

- [ ] **Step 1: Pruebas:** `test_rqf55_un_exe_con_nombre_pdf_se_rechaza_y_libera_la_reserva`; `test_rqf55_un_docx_se_acepta_como_word` (zip con `word/document.xml`); `test_rqf57_avisa_una_vez_al_80_y_otra_al_95` (tres tareas que cruzan, dos mensajes); `test_rqf56_un_fallo_libera_la_reserva_solo_al_rechazar_no_al_reintentar`.
- [ ] **Step 2–4:** correr → falla → implementar → verde. **Step 5:** commit `feat: verificación real y avisos de cuota en el trabajador (RQF-55, RQF-57)`.

### Task 6: Espacio activo, `/espacio`, crear y redimensionar

**Files:** Create `puertos/espacios.py`, `adaptadores/postgres/espacios.py`, `aplicacion/pantallas_espacios.py`; Modify `puertos/directorio.py`, `adaptadores/postgres/sistema.py` (`persona` usa `sesion.espacio_activo` y `membresia.baja IS NULL`), `aplicacion/pantallas.py`, `tests/unit/dobles_canal.py`; Test `tests/unit/test_espacios.py`, `tests/integracion/test_espacios_pg.py`.

**Interfaces:**
- Produces: `dominio/persona.py`: `Persona(usuario_id: UUID, espacio_id: UUID, rol: str, sistema: bool = False)`; `Resumen(espacio_id: UUID, nombre: str, tipo: str, rol: str, tamano_bytes: int, ocupado_bytes: int, miembros: int)`.
- Produces `Espacios` (Protocol): `listar(persona) -> list[Resumen]`; `crear(persona, nombre: str, tamano_bytes: int) -> UUID`; `redimensionar(persona, tamano_bytes: int) -> None`; `activar(persona, espacio_id: UUID) -> Persona | None`; todas levantan `LimiteExcedido(motivo: str)` (`"espacios"`, `"asignacion"`, `"ocupado"`) definido en `puertos/espacios.py`.
- Reglas: el primer privado nace con toda la asignación; crear exige `Σ tamaños + nuevo <= asignacion_bytes` y `nº espacios < max_espacios`; redimensionar no baja de lo ocupado ni sube de lo que deja la asignación; activar solo si hay membresía sin baja. Botones: `esp:ver`, `esp:act:<hex>`, `esp:nuevo`, `esp:tam:<hex>`; `/espacio` los muestra. Cada aviso del trabajador y de la recepción antepone `📂 {nombre}` si la persona tiene más de un espacio.

- [ ] **Step 1: Pruebas:** `test_rqf65_crear_dentro_de_la_asignacion_y_maximo` (5 GB: 3+2 ok, un tercero falla por `espacios`, 3+3 falla por `asignacion`); `test_rqf65_no_se_baja_por_debajo_de_lo_ocupado_ni_se_borra_nada` (Review Focus 5); `test_rqf53_cambiar_de_espacio_cambia_donde_se_guarda_y_lo_dice`; `test_rnf47_no_se_puede_activar_un_espacio_ajeno` (id de otro espacio en el botón, tres usuarios); `test_rqf65_dos_espacios_no_mezclan_archivos` (integración con dos espacios del mismo usuario).
- [ ] **Step 2–4:** correr → falla → implementar (SQL con `en_espacio`; la suma de tamaños por usuario sí cruza espacios: va por `sistema.py`) → verde. **Step 5:** commit `feat: espacios por usuario con espacio activo (RQF-53, RQF-65)`.

### Task 7: Compartir, quitar y salir

**Files:** Modify `puertos/espacios.py`, `adaptadores/postgres/espacios.py`, `adaptadores/postgres/sistema.py` (`espacio_de_invitacion` ya existe; añadir `canjear_en_espacio`), `aplicacion/pantallas_espacios.py`, `aplicacion/recepcion.py` (un usuario activo puede canjear `/start código` de espacio); Test `tests/unit/test_espacios.py`, `tests/integracion/test_espacios_pg.py`.

**Interfaces:**
- Produces `Espacios.invitar(persona, huella: str, vence: datetime) -> None` (levanta `LimiteExcedido("personas")` si `miembros >= max_personas`), `Espacios.canjear(usuario_id: UUID, huella: str, ahora: datetime) -> UUID | None`, `Espacios.quitar(persona, id_en_canal: str) -> bool` (pone `baja`, nunca borra la fila), `Espacios.salir(persona) -> bool` (falso para el dueño).
- Compartir exige confirmación: `esp:inv` muestra el aviso exacto `"Quien entre verá TODO lo que ya hay en este espacio, también lo anterior. Lo recomendado es crear otro espacio para compartir. ¿Continuar?"` con `[Sí, invitar]` (`esp:inv_si`) y `[No]`. Solo un usuario ya activo canjea; el espacio pasa a `tipo = 'compartido'` al entrar el segundo. Evento `invitar`, `unirse`, `quitar`, `salir`.

- [ ] **Step 1: Pruebas:** `test_rqf66_invitar_pide_confirmacion_y_avisa_que_vera_todo`; `test_rqf66_solo_un_usuario_activo_entra_a_un_espacio` (un desconocido con el código no entra y no recibe respuesta; Review Focus 1); `test_rqf66_maximo_de_personas` (con 3 no se emite); `test_rnf48_quitar_corta_botones_viejos_y_conserva_lo_subido` (el quitado toca `esp:ver` y nada ocurre; sus archivos siguen listados con su nombre y cuentan en la cuota del dueño; Review Focus 4); `test_rqf66_un_miembro_puede_salir_y_el_dueno_no`.
- [ ] **Step 2–4:** correr → falla → implementar → verde. **Step 5:** commit `feat: compartir, quitar y salir de un espacio (RQF-66, RNF-48)`.

### Task 8: Segundo paso y entrada a Control

**Files:** Create `puertos/segundo_paso.py`, `puertos/sesiones.py`, `adaptadores/postgres/segundo_paso.py`, `adaptadores/postgres/sesiones.py`, `aplicacion/control.py`; Modify `puertos/canal.py` (`borrar(conversacion: str, mensaje_id: str) -> None`), `adaptadores/telegram.py` (`deleteMessage`, errores sin token), `__main__.py` (`totp-admin`), `aplicacion/recepcion.py`; Test `tests/unit/test_control.py`, `tests/unit/test_telegram.py`, `tests/integracion/test_segundo_paso_pg.py`.

**Interfaces:**
- Produces `SegundoPaso` (Protocol): `abrir(usuario_id) -> Factor | None` con `Factor(secreto: str, ultimo_paso: int, respaldo: tuple[str, ...], bloqueado_hasta: datetime | None)` (el secreto ya descifrado por el adaptador con la clave maestra); `aceptar(usuario_id, paso: int) -> None`; `gastar_respaldo(usuario_id, huella: str) -> bool`; `fallar(usuario_id, ahora: datetime) -> bool` (`True` cuando acaba de bloquear 24 h); `guardar(usuario_id, secreto: str, respaldo: Sequence[str]) -> None`.
- Produces `Sesiones` (Protocol): `modo(usuario_id) -> tuple[str, datetime | None]`; `entrar_control(usuario_id, hasta: datetime) -> None`; `tocar(usuario_id, ahora: datetime) -> bool` (renueva 15 min o `False` si venció y vuelve a `mi_espacio`); `salir(usuario_id) -> None`.
- Flujo: botón `🛠 Control` (solo si `persona.sistema`) → el bot pide el código → el siguiente mensaje de texto de 6 dígitos (o un código de respaldo) se verifica con `totp.verificar`, se **borra el mensaje con `canal.borrar`** (si falla, se avisa y la sesión no se abre) y se entra. Todo `ctl:` o texto de Control exige `sistema` **y** sesión vigente; si no, no responde nada a quien no es administración y pide el código a quien sí.
- CLI `uv run python -m rag totp-admin`: lee `RAG_DATABASE_URL` y `RAG_CLAVE_MAESTRA` del entorno, escribe el secreto (base32), la URI y los 10 códigos de respaldo **una sola vez** y guarda solo secreto cifrado y huellas; si ya hay factor, pide `--reiniciar`.

- [ ] **Step 1: Pruebas:** `test_rqf67_control_exige_el_codigo_y_borra_el_mensaje`; `test_rnf50_un_codigo_repetido_o_de_otro_paso_no_entra` (Review Focus 3); `test_rqf67_cinco_fallos_bloquean_24h_y_avisan`; `test_rqf67_la_sesion_vence_a_los_15_min_y_una_accion_a_medias_pide_el_codigo`; `test_rqf67_un_codigo_de_respaldo_sirve_una_vez`; `test_rnf50_quien_no_es_administracion_no_recibe_respuesta_a_ctl` (Alba y un miembro, Review Focus 1); `test_rnf49_el_secreto_nunca_sale_en_un_mensaje_ni_en_un_error` ; integración `test_segundo_paso_se_guarda_cifrado` (el `bytea` no contiene el secreto); `test_telegram_borra_un_mensaje`.
- [ ] **Step 2–4:** correr → falla → implementar → verde. **Step 5:** commit `feat: Control con código de app autenticadora (RQF-67, RNF-49, RNF-50)`.

### Task 9: Pantallas de Control

**Files:** Create `puertos/administracion.py`, `adaptadores/postgres/administracion.py`; Modify `aplicacion/control.py`, `adaptadores/postgres/sistema.py`; Test `tests/unit/test_control.py`, `tests/integracion/test_administracion_pg.py`.

**Interfaces:**
- Produces `Administracion` (Protocol): `usuarios() -> list[ResumenUsuario]` con `ResumenUsuario(usuario_id, nombre, estado, asignacion_bytes, repartido_bytes, ocupado_bytes, espacios: tuple[ResumenEspacioAjeno, ...])` y `ResumenEspacioAjeno(nombre, tipo, tamano_bytes, ocupado_bytes, miembros: int)` (**sin nombres de miembros ni contenido**); `fijar_limites(usuario_id, *, asignacion_bytes: int | None = None, max_espacios: int | None = None, max_personas: int | None = None, tamano_max: int | None = None, permite_2_copias: bool | None = None) -> None`; `nube() -> Nube(asignado: int, ocupado: int, capacidad: int)`; `invitar_persona(huella: str, emitida_por: UUID, vence: datetime) -> None`; `canjear_persona(canal, id_en_canal, nombre, huella, ahora) -> Persona | None` (crea usuario `activo` y su primer privado con toda la asignación). La capacidad real sale de las cuentas de almacén (`CuentaDeAlmacen.capacidad`).
- Pantallas (`ctl:`): `🛠 Control` → `👥 Usuarios`, `➕ Invitar persona`, `☁️ Nubes`, `👤 Mi espacio`. Confirmación (`ctl:sí:<acción>`) para bajar una asignación, permitir 1 copia (quitar `permite_2_copias`) e invitar. Bajar la asignación bajo lo repartido no borra nada y el usuario no puede crear ni agrandar hasta liberar.

- [ ] **Step 1: Pruebas:** `test_rqf69_la_administracion_ve_asignado_frente_a_nube_real` (y advertencia si se pasa); `test_rnf45_la_administracion_no_ve_contenido_ni_nombres_ajenos` (el texto de la pantalla no contiene nombres de archivos ni de miembros de otros; el miembro de su propio espacio sí); `test_rqf64_fijar_limites_y_confirmar_los_delicados`; `test_rqf62_invitar_persona_crea_usuario_y_su_privado_con_toda_la_asignacion` (Alba entra, tiene 5 GB y un espacio; Review Focus 1: Alba no ve Control); `test_rqf64_bajar_la_asignacion_no_borra_ni_deja_crear` (Review Focus 5); `test_rqf60_cada_cambio_de_limites_queda_como_evento`.
- [ ] **Step 2–4:** correr → falla → implementar → verde. **Step 5:** commit `feat: Control con usuarios, invitación y nubes (RQF-62, RQF-64, RQF-69)`.

### Task 10: Menús, ajustes, cableado y extremo a extremo

**Files:** Modify `aplicacion/pantallas.py`, `aplicacion/recepcion.py` (marca `sistema` con `dataclasses.replace(persona, sistema=mensaje.remitente == self._admin)`), `composicion.py`, `adaptadores/telegram.py` (`presentarse`: órdenes `espacio`, `ayuda`), `docs/despliegue.md`, `docs/respaldo.md`; Test `tests/unit/test_recepcion.py`, `tests/unit/test_composicion.py`, `tests/integracion/test_extremo_a_extremo.py`.

- Menús: dueño `📁 Mis archivos` `📊 Estado` / `📂 Espacios` `👥 Compartir` / `⚙️ Ajustes` (solo propósito); miembro `📁 Mis archivos` `📊 Estado` / `📂 Espacios` `❓ Ayuda`; administración añade `🛠 Control`. ⚙️ Ajustes del dueño conserva propósito, sensible y copias (la opción «Doble» solo si su usuario `permite_2_copias`; el cambio vale para lo que envíe desde entonces, como hoy). `Estado` muestra `uso / tamaño` físico y, con 2 copias, el útil.
- `composicion.py` crea las implementaciones nuevas y `Recepcion`/`Pantallas`/`Control`; `RAG_COPIAS` queda solo como valor inicial de un espacio nuevo.
- `docs/despliegue.md`: pasos explícitos de `totp-admin` en tu PC (variables en la sesión, no en archivos; guardar los 10 códigos; añadir la clave en Google Authenticator con «Introducir clave de configuración»), y el tope de 20 MB en Render.

- [ ] **Step 1: Pruebas:** `test_rqf53_cada_rol_ve_su_menu` (tres roles); `test_doble_copia_solo_si_el_usuario_la_permite`; extremo a extremo `test_alba_entra_por_invitacion_envia_y_la_administracion_no_ve_su_archivo` (invitación en Control con código → Alba canjea → sube una foto → `Guardado` → la pantalla de Control no contiene el nombre del archivo → el espacio de la administración no lo lista; RNF-45).
- [ ] **Step 2–4:** correr → falla → implementar → `node .harness/bin/harness.mjs verify` y `uv run --env-file .env python -m pytest` verdes. **Step 5:** commit `feat: menús por rol y cableado de espacios y Control`; abrir PR a `dev`, esperar `calidad` e `imagen` y revisar Sonar. **No se publica en `main` sin pedirlo.**

---

## Self-Review

- **Cobertura:** RQF-53 (T6, T10), 54 (T1, T4), 55 (T1, T5), 56 (T4, T5), 57 (T1, T5), 60 (T9), 61 (existente en ADR-022; el cambio 1↔2 copias queda para la entrega 2 junto a reponer/retirar copias, **no** en ésta), 62 (T9), 64 (T9), 65 (T6), 66 (T7), 67 (T8), 69 (T9), RNF-45 (T9, T10), 47 (T3, T6, T7), 48 (T7), 49 (T8), 50 (T2, T8). Fuera de esta entrega: RQF-59, RQF-63 completo (suspender y revocar), RQF-68, solicitudes.
- **Decisiones mías, a vigilar:** la reserva vive en `tarea.reservado` y la ocupación se calcula (sin `uso_espacio` ni `reserva_cuota`); `invitacion_persona` es tabla del sistema porque aún no existe espacio; la sesión es por usuario (solo hay chats privados), no por conversación; el rol `administrador` de `membresia` es el dueño.
- **Tipos:** `Persona.sistema`, `Limites`, `Admision`, `Uso`, `Factor`, `Resumen`, `ResumenUsuario`, `LimiteExcedido` se definen en el task que los produce y se usan igual en los demás.
- **Proporción:** diez tareas; cada una cierra con su prueba y su commit.
