# Espacios, Entrega 2A (proteger y limpiar) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Suspender y revocar usuarios, borrar espacios con papelera de 7 días y depuración real, cambiar entre 1 y 2 copias por espacio, y avisar de las entradas por invitación.

**Architecture:** Hexagonal, igual que la Entrega 1. Los estados del espacio y del usuario filtran el acceso en una sola consulta (`persona`, `activar_espacio`, `espacios_de`). Lo que cruza espacios (depurar, reponer y retirar copias) vive en `adaptadores/postgres/sistema.py` (ADR-020) detrás de un puerto `Mantenimiento`, con un servicio en `aplicacion/` y un trabajador nuevo que duerme hasta la próxima fecha (Neon).

**Tech Stack:** Python 3.12, psycopg 3 asíncrono, Alembic (migración 0007), pytest, ruff, mypy. Sin dependencias nuevas.

**Spec:** `docs/superpowers/specs/2026-12-11-espacios-entrega-2a-design.md`. También gobiernan `docs/SGI-AMP-002_workspaces-autenticacion.md`, ADR-023/024/025 y RQF-61, RQF-63, RQF-65.

## Global Constraints

- Comandos: `uv run python -m pytest|ruff|mypy` (nunca los `.exe` del entorno). Pruebas completas: `uv run --env-file .env python -m pytest -q --no-cov`. Tarea hecha solo si `node .harness/bin/harness.mjs verify` pasa.
- Dependencias solo con `uv add` y preguntando antes: este plan no agrega ninguna.
- Dependencias hacia adentro (RNF-41): `dominio` → `puertos` → `aplicacion` → `adaptadores`/`trabajadores`. `tests/unit/test_arquitectura.py` lo comprueba.
- SQL a mano con parámetros; nunca se arma SQL con datos. Los datos de un espacio se tocan solo dentro de `en_espacio` (ADR-017); lo que cruza espacios, solo en `sistema.py` con la conexión del dueño (ADR-020). Las tablas nuevas del sistema no dan permisos a `rag_app`.
- Nombres del dominio en español (`docs/context/glossary.md`). Cada prueba de un requisito nombra su RQF-xx o RNF-xx (PA-01).
- La administración nunca ve el contenido de un espacio ni los nombres de sus miembros (RNF-45).
- Repositorio público: datos de prueba ficticios. Nunca leer ni imprimir `.env*`, claves ni secretos.
- PostgreSQL local solo mientras se necesita: `pg encender` antes de las pruebas de integración y `Stop-Service postgresql-x64-18` al terminar, también si algo falla. Al terminar no dejar procesos propios (`tasklist`).
- Ramas: trabajo en `feat/espacios-2a`, PR a `dev` (squash) con `calidad` e `imagen` en verde. Nunca a `main` sin que la persona lo pida.
- Una decisión nueva es un archivo nuevo en `docs/adr/` (ADR-026) y una fila en `docs/adr/README.md`.

## Review Focus

1. Un invitado de un espacio cuyo dueño fue revocado, o cuyo espacio está en papelera, no debe poder activarlo, enviar ni recibir nada: se prueba en `persona`, `activar_espacio` y `espacios_de` (Tarea 1).
2. Suspender o revocar a quien tiene una sesión de Control abierta o un nombre pendiente: el cambio corta la sesión de inmediato (Tarea 2).
3. La administración no puede suspenderse ni revocarse a sí misma, ni revocar a quien ya está revocado, ni reactivar a un revocado (Tarea 2).
4. Borrar un espacio con un archivo a medio guardar (tarea en curso): la depuración no deja filas huérfanas ni objetos sin borrar; si una nube falla, se reintenta y nunca se borran las filas antes que los objetos (Tarea 4).
5. Pasar a 2 copias cuando no cabe el doble en el espacio: se rechaza antes de encolar; volver a 1 y a 2 rápido no duplica ni pierde copias (Tarea 5).

---

## Ampliación pedida el 2026-12-11: vaciar el espacio

La persona pidió poder **limpiar su espacio y dejarlo vacío**. Se agrega «🧹 Vaciar este espacio» (solo el dueño, escribiendo el nombre exacto; vale también para su único espacio). La migración 0007 suma `espacio.vaciar_pendiente boolean NOT NULL DEFAULT false`. La Tarea 1 hace que la admisión de archivos rechace mientras esté marcado (motivo `vaciando`, con aviso). La Tarea 3 agrega la acción y la pantalla (`esp:vaciar`, mismo diálogo de nombre con `pendiente="vaciar:<hex>"`) y `Espacios.vaciar(persona, escrito) -> None`. La Tarea 4 hace que el servicio también vacíe los espacios marcados (objetos en nube primero, luego filas de `ajuste_copia`, `tanda`, `tarea`, `recepcion`, `copia`, `archivo`; conserva espacio, miembros, invitaciones y eventos) y baje la marca. Pruebas: `test_rqf65_vaciar_deja_el_espacio_sin_archivos_ni_objetos_y_conserva_miembros`, `test_rqf65_mientras_se_vacia_no_se_admiten_archivos`, `test_rqf65_vaciar_pide_el_nombre_y_vale_con_un_solo_espacio`.

## Mapa de archivos

- `migraciones/versions/0007_papelera_y_copias.py` (crear): estado y fecha de papelera del espacio, tabla del sistema `ajuste_copia`.
- `dominio/espacios.py` (modificar): reglas puras `motivo_de_borrado`, constante `DIAS_DE_PAPELERA`.
- `puertos/espacios.py`, `puertos/administracion.py` (modificar): `borrar`, `recuperar`, `papelera`; `cambiar_estado`.
- `puertos/mantenimiento.py` (crear): lo que necesita el servicio de mantenimiento.
- `aplicacion/mantenimiento.py` (crear): `Mantenimiento` (servicio): `depurar`, `ajustar_copias`, `proxima`.
- `trabajadores/mantenimiento.py` (crear): bucle que duerme hasta la próxima fecha.
- `adaptadores/postgres/sistema.py` (modificar), `espacios.py`, `administracion.py`, `mantenimiento.py` (crear): SQL y adaptadores delgados.
- `aplicacion/pantallas_control.py`, `pantallas_espacios.py`, `pantallas.py`, `recepcion.py` (modificar): botones, confirmaciones, avisos.
- `composicion.py` (modificar): cableado y arranque del trabajador.
- `docs/adr/ADR-026-*.md`, `docs/adr/README.md`, `docs/despliegue.md`, `docs/SGI-SRS-001_requisitos.md` (si recoge estados) (modificar/crear).

---

### Task 1: Migración 0007 y acceso según el estado del espacio y del dueño

**Files:**
- Create: `src/rag/adaptadores/postgres/migraciones/versions/0007_papelera_y_copias.py`
- Modify: `src/rag/adaptadores/postgres/sistema.py` (`persona`, `activar_espacio`, `espacios_de`, `OCUPADO` si hace falta)
- Test: `tests/integracion/test_acceso_estados_pg.py`, ampliar `tests/integracion/test_espacios_esquema.py`

**Interfaces:**
- Produces (esquema): `espacio.estado text NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo','en_papelera'))`, `espacio.borrar_en timestamptz` (nulo salvo en papelera); tabla del sistema `ajuste_copia(id uuid PK, espacio_id uuid NOT NULL REFERENCES espacio, archivo_id uuid NOT NULL, accion text NOT NULL CHECK (accion IN ('reponer','retirar')), estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','hecha')), intentos int NOT NULL DEFAULT 0, error text, no_antes_de timestamptz NOT NULL DEFAULT now(), UNIQUE (archivo_id, accion))` sin permisos para `rag_app`.
- Produces (regla): una persona **puede acceder** a un espacio si su membresía no tiene baja, el espacio está `activo` y el dueño del espacio no está `revocado`. Constante SQL `ACCESO` en `sistema.py` reutilizada por las tres consultas.

- [ ] **Step 1: Test que falla** en `test_acceso_estados_pg.py`: crea administración (dueña de A), usuaria Alba (dueña de B) e invitada en A; `test_rqf63_un_invitado_pierde_el_acceso_si_el_dueno_es_revocado` (Alba activa A, se revoca a la dueña: `persona()` de Alba devuelve su propio B, `activar_espacio(Alba, A)` devuelve None, A no aparece en `espacios_de(Alba)`); `test_rqf63_un_suspendido_no_entra_pero_sus_invitados_si` (dueña suspendida: `persona()` de ella es None; Alba sigue activando A); `test_rqf65_un_espacio_en_papelera_no_se_activa_ni_se_lista` (UPDATE espacio SET estado='en_papelera'; mismo comportamiento que el revocado, y `espacios_de` del dueño sí lo omite). Ampliar `test_espacios_esquema.py`: `ajuste_copia` existe y `rag_app` no tiene SELECT sobre ella.
- [ ] **Step 2: Correr** `uv run --env-file .env python -m pytest tests/integracion/test_acceso_estados_pg.py tests/integracion/test_espacios_esquema.py -q --no-cov`. Expected: FAIL (columnas y filtros no existen).
- [ ] **Step 3: Migración 0007** con el esquema de Interfaces (`down_revision = "0006"`, `downgrade` que lo deshace en orden inverso).
- [ ] **Step 4: Aplicar `ACCESO`** en `persona`, `activar_espacio` y `espacios_de`: unir `espacio e` y `usuario d ON d.id = e.dueno_id` y exigir `e.estado = 'activo' AND d.estado <> 'revocado'`. Una membresía de un espacio sin dueño (`dueno_id` nulo, datos antiguos) sigue valiendo: usar `LEFT JOIN` y `coalesce(d.estado,'activo')`.
- [ ] **Step 5: Correr** los dos archivos y luego `uv run --env-file .env python -m pytest -q --no-cov`. Expected: PASS y suite completa en verde.
- [ ] **Step 6: Commit** `feat: estado del espacio y acceso según el dueño (RQF-63, RQF-65)`.

---

### Task 2: Suspender, reactivar y revocar usuarios (RQF-63)

**Files:**
- Modify: `src/rag/puertos/administracion.py`, `src/rag/adaptadores/postgres/administracion.py`, `src/rag/adaptadores/postgres/sistema.py`, `src/rag/aplicacion/pantallas_control.py`, `tests/unit/dobles_canal.py` (`AdministracionFalsa`)
- Test: `tests/unit/test_control.py`, `tests/integracion/test_administracion_pg.py`

**Interfaces:**
- Consumes: `Administracion` y `PantallasDeControl` de la Entrega 1; callback `ctl:u:<hex>` de la ficha del usuario.
- Produces: `Administracion.cambiar_estado(self, usuario_id: UUID, estado: Literal["activo","suspendido","revocado"], *, por: UUID) -> bool` (False si la transición no vale). `sistema.cambiar_estado_usuario(url, usuario_id, estado, por) -> bool`. Transiciones válidas: `activo→suspendido`, `suspendido→activo`, `activo→revocado`, `suspendido→revocado`; nunca desde `revocado`, nunca sobre `por` mismo. Efecto: actualiza `usuario.estado`, pone la `sesion` en `mi_espacio` con `control_hasta`, `pendiente` y `espacio_activo` nulos, y deja un evento `suspender`/`reactivar`/`revocar` en el primer espacio del usuario. Callbacks: `ctl:e:<hex>:<s|r|a>` pide confirmación, `ctl:si:e:<hex>:<s|r|a>` ejecuta.

- [ ] **Step 1: Tests que fallan.** Integración: `test_rqf63_las_transiciones_validas_y_las_que_no` (las cuatro válidas dan True; `revocado→activo`, `revocado→suspendido` y cambiarse a uno mismo dan False y no cambian nada); `test_rqf63_cambiar_el_estado_corta_la_sesion_y_deja_evento` (sesión en control y con pendiente → queda cerrada; evento escrito). Unidad: `test_rqf63_la_ficha_ofrece_suspender_y_revocar_con_confirmacion` (botón en la ficha, el toque `ctl:e:..` muestra «¿Seguro?» y no cambia nada; `ctl:si:e:..` llama a `cambiar_estado`), `test_rqf63_a_un_suspendido_se_le_ofrece_reactivar_y_a_un_revocado_nada` y `test_rqf63_la_administracion_no_ve_botones_sobre_si_misma`.
- [ ] **Step 2: Correr** ambos archivos. Expected: FAIL (`cambiar_estado` no existe).
- [ ] **Step 3: Implementar** `sistema.cambiar_estado_usuario` en una transacción con `SELECT ... FOR UPDATE` sobre el usuario y la validación de la transición en el mismo SQL; `AdministracionPostgres.cambiar_estado` delgado; la ficha (`_usuario`) agrega los botones según `u.estado` y no los muestra si `u.usuario_id` es el de quien mira; confirmaciones con el estilo de `_copias`/`_aplicar`. El texto de revocar avisa: «Sus espacios quedan sin acceso para nadie hasta que se borren».
- [ ] **Step 4: Correr** los dos archivos y la suite completa. Expected: PASS.
- [ ] **Step 5: Commit** `feat: suspender, reactivar y revocar desde Control (RQF-63)`.

---

### Task 3: Borrar espacio con papelera de 7 días (RQF-65)

**Files:**
- Modify: `src/rag/dominio/espacios.py`, `src/rag/puertos/espacios.py`, `src/rag/dominio/persona.py` (`Resumen.estado`, `Resumen.borrar_en`), `src/rag/adaptadores/postgres/sistema.py`, `src/rag/adaptadores/postgres/espacios.py`, `src/rag/aplicacion/pantallas_espacios.py`, `tests/unit/dobles_canal.py` (`EspaciosFalso`)
- Test: `tests/unit/test_espacios_reglas.py`, `tests/unit/test_espacios.py`, `tests/integracion/test_espacios_pg.py`

**Interfaces:**
- Consumes: Tarea 1 (columnas y `ACCESO`); `sesion.pendiente` con prefijo propio.
- Produces: `dominio.espacios.DIAS_DE_PAPELERA = 7` y `motivo_de_borrado(nombre_real: str, escrito: str, es_dueno: bool, espacios_propios: int) -> str | None` con motivos `"dueno"`, `"unico"`, `"nombre"`. `Espacios.borrar(persona, escrito: str, ahora: datetime) -> None` (levanta `LimiteExcedido` con el motivo), `Espacios.recuperar(persona, espacio_id: UUID) -> bool`, `Espacios.papelera(persona) -> list[Resumen]` (solo los del dueño, con `borrar_en`). Callbacks: `esp:borrar` (pide escribir el nombre con `pendiente="borrar:<hex>"`), `esp:pap` (lista), `esp:rec:<hex>`. Tras borrar, la sesión de todos pasa a otro espacio (el propio del dueño; los invitados vuelven a su privado) y el menú se reenvía.

- [ ] **Step 1: Tests que fallan.** Reglas: `test_rqf65_motivos_de_borrado` (no dueño → `dueno`; único espacio → `unico`; nombre distinto, también con otra capitalización → `nombre`; todo bien → None). Unidad: `test_rqf65_borrar_pide_escribir_el_nombre_y_lo_manda_a_la_papelera` (flujo `esp:borrar` → texto con el nombre → «a la papelera, 7 días»), `test_rqf65_con_otro_nombre_no_se_borra`, `test_rqf65_desde_la_papelera_se_recupera` y `test_rqf65_un_invitado_no_ve_borrar`. Integración: `test_rqf65_borrar_marca_papelera_con_fecha_a_siete_dias_y_recuperar_la_limpia`; `test_rqf65_en_papelera_el_tamano_sigue_contado_en_la_asignacion` (el `Cupo.repartido` no baja hasta depurar).
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** las reglas puras; `sistema.borrar_espacio(url, usuario_id, espacio_id, ahora)` (UPDATE `estado='en_papelera', borrar_en = ahora + 7 días`, evento `borrar`, sesiones que lo tenían activo vuelven al propio del usuario), `recuperar_espacio` (solo si `en_papelera` y dueño), `papelera_de`. El nombre se compara tras `strip()`, sin distinguir mayúsculas. La pantalla de Espacios agrega «🗑 Borrar este espacio» (solo dueño, solo si tiene más de uno) y «♻️ Papelera» cuando hay alguno.
- [ ] **Step 4: Correr** archivos tocados y suite completa. Expected: PASS.
- [ ] **Step 5: Commit** `feat: borrar espacio con papelera de 7 días (RQF-65)`.

---

### Task 4: Depuración real de lo que venció (AC-04, AC-15)

**Files:**
- Create: `src/rag/puertos/mantenimiento.py`, `src/rag/aplicacion/mantenimiento.py`, `src/rag/adaptadores/postgres/mantenimiento.py`, `src/rag/trabajadores/mantenimiento.py`
- Modify: `src/rag/adaptadores/postgres/sistema.py`, `src/rag/composicion.py`
- Test: `tests/unit/test_mantenimiento.py`, `tests/integracion/test_depuracion_pg.py`, `tests/unit/test_composicion.py`

**Interfaces:**
- Consumes: `CuentaDeAlmacen.borrar(objeto: str) -> None` y `ErrorDeCuenta` (`puertos/cuenta.py`); columnas de la Tarea 1.
- Produces: `puertos.mantenimiento.Depurable` (dataclass: `espacio_id`, `objetos: tuple[tuple[str, str], ...]` pares `(cuenta, objeto)`); `RepositorioDeMantenimiento` (Protocol) con `vencidos(ahora: datetime) -> list[UUID]`, `objetos_de(espacio_id: UUID) -> Depurable`, `borrar_filas(espacio_id: UUID) -> None`, `proxima(ahora) -> datetime | None`. `aplicacion.mantenimiento.Mantenimiento(repositorio, cuentas: Sequence[CuentaDeAlmacen], reloj)` con `async depurar() -> int` (cuántos espacios depuró) y `async proxima() -> datetime | None`. `trabajadores.mantenimiento.TrabajadorDeMantenimiento(servicio, reloj)` con `ejecutar()` y `despertar()`.
- Orden obligatorio: borrar **primero** los objetos en las nubes y **solo si todos se borraron** (o ya no existían) borrar las filas; ante un fallo de nube, se anota el error en el log, se deja el espacio en papelera y se reintenta en el siguiente ciclo (5 minutos). `borrar_filas` recorre en una transacción todas las tablas con columna `espacio_id` en este orden de dependencia: `ajuste_copia`, `tanda`, `tarea`, `recepcion`, `copia`, `archivo`, `evento`, `invitacion`, `membresia`, `sesion` (poner `espacio_activo` en NULL), y por último `espacio`.

- [ ] **Step 1: Tests que fallan.** Unidad con dobles: `test_rqf65_depurar_borra_objetos_y_luego_filas` (orden registrado), `test_rqf65_si_una_nube_falla_no_se_borran_las_filas_y_se_reintenta` (primer ciclo falla, segundo pasa), `test_rqf65_un_objeto_ya_ausente_no_impide_depurar`, `test_rqf65_no_depura_lo_que_aun_no_vence`. Integración: `test_rqf65_depurar_deja_cero_filas_en_toda_tabla_con_espacio_id` (consulta `information_schema.columns` por `espacio_id`, arma un espacio con archivo, copia, tarea, recepción, invitación y miembro, depura y exige cero filas en todas), `test_rqf65_depurar_devuelve_el_tamano_a_la_asignacion` (`Cupo.repartido` baja) y `test_rnf45_la_depuracion_no_toca_otros_espacios`.
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** servicio, puerto, `sistema.depurables/objetos/borrar_filas/proxima_depuracion`, adaptador delgado y el trabajador con el mismo patrón de `Trabajador.ejecutar` (duerme hasta la próxima fecha, máximo 5 minutos si hubo fallo). Cablear en `composicion.py` junto a los otros trabajadores y apagarlo con ellos.
- [ ] **Step 4: Correr** los tres archivos y la suite. Expected: PASS. Mutación: quitar la espera «solo si todos se borraron» debe hacer fallar `test_rqf65_si_una_nube_falla...`.
- [ ] **Step 5: Commit** `feat: depuración de espacios vencidos (RQF-65, AC-15)`.

---

### Task 5: Cambio entre 1 y 2 copias por espacio (RQF-61)

**Files:**
- Modify: `src/rag/puertos/directorio.py` (`elegir_copias` devuelve `None` o levanta `LimiteExcedido`), `src/rag/adaptadores/postgres/directorio.py`, `sistema.py`, `src/rag/aplicacion/pantallas.py` (`_elegir_copias`), `src/rag/puertos/mantenimiento.py`, `src/rag/aplicacion/mantenimiento.py`, `src/rag/adaptadores/postgres/mantenimiento.py`, `src/rag/aplicacion/almacen.py` si hace falta un método de reposición
- Test: `tests/unit/test_recepcion.py`, `tests/unit/test_mantenimiento.py`, `tests/integracion/test_copias_pg.py`

**Interfaces:**
- Consumes: Tarea 4 (servicio y trabajador); `copia(archivo_id, cuenta, objeto, huella_cifrada, tamano)`, `Almacen` y `CuentaDeAlmacen.subir/bajar/borrar`; tabla `ajuste_copia`.
- Produces: `Directorio.elegir_copias(persona, copias)` ahora, si el valor cambia y el espacio tiene archivos conservados, inserta en la misma transacción una fila `ajuste_copia` por archivo (`reponer` si pasa a 2, `retirar` si pasa a 1; `ON CONFLICT (archivo_id, accion) DO NOTHING`, y al encolar una acción se borran las pendientes de la contraria del mismo archivo) y despierta al trabajador. Pasar a 2 cuando `ocupado_fisico × 2 > tamano_bytes` levanta `LimiteExcedido("ocupado")`. `Mantenimiento.ajustar_copias() -> int` procesa las filas vencidas: **reponer** baja el objeto cifrado de la copia existente, lo sube a una cuenta de **otro proveedor** con espacio, verifica la huella y anota la copia; **retirar** borra en la nube la copia sobrante (la de la cuenta con menos espacio libre) y luego su fila. Cada fila se marca `hecha`; un fallo reintenta con espera creciente (misma escala `ESPERAS` del trabajador de conservación).
- Callbacks: `copias:<n>` pide confirmación con el aviso de riesgo o de doble espacio; `copias_si:<n>` aplica.

- [ ] **Step 1: Tests que fallan.** Integración: `test_rqf61_pasar_a_dos_copias_encola_una_reposicion_por_archivo`, `test_rqf61_no_cabe_el_doble_se_rechaza_sin_encolar`, `test_rqf61_volver_a_una_copia_cancela_las_reposiciones_pendientes`, `test_rqf61_reponer_crea_la_segunda_copia_verificada_en_otro_proveedor` (cuentas tipo carpeta), `test_rqf61_retirar_borra_el_objeto_sobrante_y_su_fila_y_conserva_una`, `test_rqf61_la_cuota_fisica_baja_al_retirar_y_sube_al_reponer`. Unidad: `test_rqf61_pasar_a_dos_muestra_el_aviso_y_pide_confirmar` y `test_rqf61_pasar_a_una_avisa_del_riesgo_de_perder_el_archivo`.
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** lo de Interfaces. La reposición reutiliza el cifrado existente (no re-cifra): copia bytes del objeto y verifica con `huella_cifrada`.
- [ ] **Step 4: Correr** los archivos tocados y la suite. Expected: PASS. Mutación: reponer sin verificar la huella debe hacer fallar `test_rqf61_reponer_crea_la_segunda_copia_verificada...`.
- [ ] **Step 5: Commit** `feat: cambio de 1 a 2 copias por espacio con reposición y retiro (RQF-61)`.

---

### Task 6: Avisos de entrada, ADR-026, documentación y cierre

**Files:**
- Modify: `src/rag/aplicacion/pantallas_espacios.py` (`canjear`), `src/rag/aplicacion/recepcion.py`, `src/rag/adaptadores/postgres/sistema.py`, `src/rag/puertos/espacios.py`, `docs/despliegue.md`, `docs/adr/README.md`, `docs/SGI-SRS-001_requisitos.md` (solo si trata los estados)
- Create: `docs/adr/ADR-026-papelera-y-depuracion-de-espacios.md`
- Test: `tests/unit/test_espacios.py`, `tests/unit/test_recepcion.py`, `tests/integracion/test_extremo_a_extremo_2a.py`

**Interfaces:**
- Consumes: `Espacios.canjear(usuario_id, huella, ahora) -> UUID | None`; el id de la administración en `Recepcion` (`self._admin`).
- Produces: `Espacios.dueno_de(espacio_id: UUID) -> tuple[str, str] | None` (canal e id del dueño, para avisarle); aviso al dueño «<nombre> entró a <espacio>» tras un canje de código de espacio; aviso a la administración «<nombre> usó una invitación de persona nueva» tras `canjear_persona`. Si enviar el aviso falla (`ErrorDeCanal`), se ignora: nunca bloquea la entrada.

- [ ] **Step 1: Tests que fallan.** `test_rqf66_el_dueno_recibe_un_aviso_cuando_alguien_entra_a_su_espacio`, `test_rqf62_la_administracion_recibe_un_aviso_cuando_alguien_usa_su_invitacion`, `test_un_aviso_que_falla_no_impide_la_entrada`. Extremo a extremo (cuentas tipo carpeta, Telegram simulado, como `test_alba.py`): `test_alba_es_suspendida_reactivada_y_su_espacio_borrado_y_depurado` (la administración suspende a Alba y ella queda sin respuesta; la reactiva; Alba borra un segundo espacio, lo recupera, lo vuelve a borrar y, con el reloj adelantado 8 días, el trabajador lo depura y los objetos desaparecen de la carpeta de la nube).
- [ ] **Step 2: Correr.** Expected: FAIL.
- [ ] **Step 3: Implementar** los avisos y `dueno_de`; escribir ADR-026 (decisión: papelera de 7 días, depuración por trabajador con borrado de nubes antes que filas, revocar bloquea a los invitados; alternativas descartadas: borrado inmediato y traspaso de dueño) y su fila en el README; en `docs/despliegue.md` una sección «Suspender, revocar y borrar» con lo que ve cada rol y cuándo se libera el espacio.
- [ ] **Step 4: Verificación completa.** `node .harness/bin/harness.mjs verify` y `uv run --env-file .env python -m pytest -q` (con cobertura). Expected: verify pasa; suite en verde; cobertura nueva ≥ 80 %.
- [ ] **Step 5: Commit** `feat: avisos de entrada, ADR-026 y documentación de la Entrega 2A`; luego push de `feat/espacios-2a`, PR a `dev`, esperar `calidad`/`imagen` y Sonar, y fusionar con squash. Apagar PostgreSQL local y comprobar que no queden procesos propios.
