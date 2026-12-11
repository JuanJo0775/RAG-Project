# SGI-AMP-001 · Espacios privados y compartidos con políticas

Estado: aprobado (11-dic-2026). Acuerdo AC-24 y ADR-023. **Reemplazado en parte por SGI-AMP-002 (ADR-024, ADR-025): ver su sección 7 antes de usar este documento.** Ampliación del diseño (SGI-SDD-001) propuesta por el usuario.

Contexto de uso: el sistema apunta a ofrecerse como servicio más adelante, pero hoy es de uso personal, con 3 personas como máximo. El diseño no debe complicarse más de lo que ese uso pide.

Se alinea con decisiones ya tomadas en la implementación: ADR-019 / AC-23 (archivos repetidos solo dentro de un espacio), ADR-020 (único módulo que consulta entre espacios), ADR-022 (una copia por defecto; 1 o 2 por espacio desde el bot).

## 1. Qué cambia

- Se adelanta RQF-50 (varios espacios y miembros), antes P3.
- Cada espacio tiene una política: cuota, copias, tipos de archivo, tamaño máximo, parte del tope de IA, sensible, máximo de miembros.
- El usuario trabaja en un espacio activo.
- Se conserva todo lo demás: espacio como frontera de seguridad (ADR-014), seis permisos (DS-02), originales por huella dentro de cada espacio (ADR-019).

## 2. Espacios, roles e ingreso

### 2.1 Tipos

| Tipo | Quién lo crea | Miembros |
| --- | --- | --- |
| Privado | El administrador del sistema, a pedido del usuario | Solo su dueño |
| Compartido | El administrador del sistema | Los que agreguen el administrador del sistema o el del espacio |

- Un usuario tiene como máximo un espacio privado.
- **El privado no se crea solo.** Quien entra invitado a un compartido solo tiene acceso a ese espacio y puede subir archivos en él. Si quiere su propio privado, lo pide (`/pedir_privado`) y el administrador del sistema lo aprueba o lo niega.
- El administrador del sistema ve nombre, dueño, miembros y uso de cada espacio, nunca el contenido de un privado ajeno.

### 2.2 Roles

| Rol | Alcance | Puede |
| --- | --- | --- |
| Administrador del sistema | Todo | Crear espacios, aprobar privados, fijar políticas, invitar y revocar, ver uso (no contenido) |
| Administrador del espacio | Un compartido | Invitar personas a ese espacio dentro del máximo de miembros, quitar miembros, depurar, cambiar la descripción |
| Miembro | Un espacio | Consultar, incorporar, corregir y exportar |

En su privado, el dueño es administrador del espacio, pero no cambia su propia política.

### 2.3 Invitación a un compartido

1. El administrador del espacio usa `/invitar` dentro de ese espacio; el código queda atado al espacio.
2. El invitado entra con `/start código` y queda como miembro solo de ese espacio, con los cuatro permisos de uso.
3. Se avisa al administrador del sistema.
4. El máximo de miembros del espacio se respeta; si está lleno, el código no se emite.

### 2.4 Espacio activo

- Cada conversación tiene un espacio activo: el privado si existe; si no, el único compartido del usuario.
- `/espacio` lista los espacios del usuario y cambia el activo; el cambio cierra el contexto de conversación (AC-14).
- Cada aviso "recibido" y "organizado" dice en qué espacio quedó.
- Las consultas buscan solo en el espacio activo.
- Si un mensaje nombra otro espacio, el sistema pregunta antes de cambiar.

## 3. Políticas por espacio

### 3.1 Valores (aprobados como defecto el 11-dic-2026)

| Política | Qué limita | Por defecto |
| --- | --- | --- |
| Cuota | Espacio físico ocupado en el grupo | 5 GB, cambiable por el administrador |
| Copias | 1 o 2 cuentas por original (ADR-022) | 1 |
| Tipos de archivo | Imagen, PDF, Word, hoja de cálculo, presentación, audio, texto, ZIP | Todos |
| Tamaño máximo por archivo | Un archivo | 50 MB (nunca más que el límite del canal) |
| Parte del tope de IA | USD al mes | Usa el tope global |
| Sensible | Enrutamiento de IA (DS-10, AC-21) | No |
| Máximo de miembros | Compartidos | 5 |

Los defectos se guardan como política del sistema y se aplican a cada espacio nuevo. El video sigue excluido (AC-13).

### 3.2 Cómo se cuenta

- La cuota mide espacio físico: tamaño × copias. Con 2 copias, 5 GB alcanzan para unos 2,5 GB de archivos. `/estado` muestra cuota física y espacio útil.
- Cuentan los originales del espacio con sus versiones; del audio, la transcripción (AC-12).
- Texto, organización e índices no cuentan; se muestran aparte.
- Un archivo repetido dentro del espacio cuenta una vez; en otro espacio es otro objeto y cuenta allí (ADR-019).
- La depuración libera cuota.
- El tipo se reconoce por el contenido, no por la extensión.

### 3.3 Copias por espacio

- Pasar a 2 copias pone en cola las segundas copias de lo ya guardado si la cuota alcanza; si no, se avisa y no se cambia.
- Pasar a 1 copia retira las segundas copias por la cola de sincronización, sin tocar el original; se advierte el riesgo y se registra.
- Con 1 copia, perder la cuenta es perder esos originales salvo el respaldo en disco (ADR-021).
- Las copias de la base de datos se hacen siempre.

### 3.4 Cuotas y capacidad del grupo

- La suma de cuotas puede superar la capacidad física del grupo; al asignar, el administrador ve suma, uso real y capacidad, y confirma si se pasa.
- Avisos del grupo al 70 % y 85 % (SD-04).
- Si el grupo se llena antes que las cuotas, manda el grupo y se avisa.

## 4. Comportamiento, comandos y datos

### 4.1 Ingesta

| Momento | Comprobación | Si no cumple |
| --- | --- | --- |
| E1, datos del canal | Tipo declarado, tamaño máximo, cuota (tamaño × copias) | No se descarga; aviso con motivo y uso |
| E1, si cumple | Reserva atómica en la cuota | — |
| E2, tras descargar | Tipo real y tamaño real | Se descarta el temporal, se libera la reserva, se avisa |
| E2, al tener las copias | La reserva pasa a uso confirmado | — |
| ZIP | Cada archivo interno contra los tipos | Se omite y se lista |

Nunca se confirma "recibido" para algo rechazado; un rechazo no afecta al resto del mensaje.

### 4.2 Avisos y cambios

- Avisos únicos al 80 % y 95 %; al 100 % se rechazan archivos, pero texto, consultas y generación siguen.
- Bajar la cuota bajo el uso no borra nada; el espacio deja de aceptar archivos.
- Quitar un tipo no afecta lo guardado.
- Quitar un miembro deja sus aportes con su procedencia.
- Revocar un usuario conserva su privado sin acceso; borrarlo exige depuración (AC-15).
- Cada cambio de política o de miembros es un evento.

### 4.3 Comandos

| Comando | Quién | Qué hace |
| --- | --- | --- |
| /espacio | Todos | Lista mis espacios y cambia el activo |
| /pedir_privado | Usuario sin privado | Pide un espacio privado al administrador del sistema |
| /invitar | Administrador del sistema o del espacio | Código de un uso atado al espacio |
| /miembro | Administrador del sistema o del espacio | Quita miembros |
| /espacios | Administrador del sistema | Espacios con dueño, tipo, miembros, uso y copias (sin contenido); solicitudes de privado pendientes |
| /nuevo_compartido | Administrador del sistema | Crea un compartido |
| /politica | Administrador del sistema | Cambia cuota, copias, tipos, tamaño, IA, sensible, máximo de miembros y defectos |

### 4.4 Datos

| Cambio | Detalle |
| --- | --- |
| espacio | Tipo (privado o compartido) y dueño (solo privados); un privado por usuario (restricción única) |
| politica_espacio (nueva) | Cuota, copias, tipos, tamaño máximo, parte del tope de IA, máximo de miembros |
| politica_sistema (nueva) | Valores por defecto |
| invitacion | Agrega el espacio de destino y quién la emitió |
| solicitud_privado (nueva) | Usuario, fecha, estado (pendiente, aprobada, negada), quién resolvió |
| reserva_cuota (nueva) | Espacio, recepción, bytes, vence en |
| uso_espacio (nueva) | Bytes físicos confirmados; recalculable |
| sesion_canal (nueva) | Usuario, conversación, espacio activo |

Las tablas sin espacio (política del sistema, solicitudes) se leen por el módulo de sistema (ADR-020); lo demás por la unidad de trabajo con su espacio (ADR-017).

## 5. Requisitos

| Id | Requisito (el sistema debe…) | Prio. | Verif. |
| --- | --- | --- | --- |
| RQF-51 | Crear un espacio privado solo cuando el administrador del sistema aprueba la solicitud del usuario; uno como máximo por usuario | P1 | E, S |
| RQF-52 | Crear compartidos y permitir al administrador del sistema y al del espacio invitar y quitar miembros dentro del máximo | P1 | E, S |
| RQF-53 | Mantener espacio activo por conversación, cambiarlo con /espacio e indicarlo en cada aviso | P1 | E |
| RQF-54 | Rechazar en E1 tipo no permitido, tamaño excesivo o falta de cuota, con aviso y sin afectar el resto del mensaje | P1 | I, E |
| RQF-55 | Verificar en E2 el tipo real por contenido | P1 | I, S |
| RQF-56 | Reservar cuota de forma atómica y liberarla si la conservación falla | P1 | I |
| RQF-57 | Avisar al 80 % y 95 % de la cuota | P1 | I |
| RQF-58 | Mostrar uso por espacio, suma de cuotas y capacidad del grupo, y advertir la sobreasignación | P1 | E |
| RQF-59 | Aplicar la parte del tope de IA por espacio con la degradación del tope global | P2 | I |
| RQF-60 | Registrar cada cambio de política o de miembros como evento | P1 | I |
| RQF-61 | Cambiar entre 1 y 2 copias por espacio contando la cuota en espacio físico, advirtiendo y registrando el riesgo, y reponiendo o retirando segundas copias por la cola | P1 | I, R |
| RNF-45 | Contenido de un privado visible para otro usuario, incluido el administrador | 0 | S |
| RNF-46 | Archivos conservados por encima de la cuota | 0 | I |
| RNF-47 | Invitados a un compartido con acceso a otro espacio | 0 | S |

RQF-50 pasa de P3 a P1, cubierto por RQF-51 y RQF-52.

## 6. Documentos actualizados

| Documento | Cambio |
| --- | --- |
| SGI-BASE-001 | AC-24 y versión 1.4 |
| SGI-SDD-001 | Sección 16 que remite a esta ampliación |
| docs/adr | ADR-023 |
| SGI-SRS-001 | RQF-51 a RQF-61, RNF-45 a RNF-47; RQF-50 a P1 |
| SGI-PLAN-001 | Reparto entre I1 e I6 |
