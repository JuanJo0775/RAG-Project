# Bot de Telegram: interfaz y «Mis archivos»: diseño

Estado: **propuesto** (11-dic-2026). Requisitos: RQF-14, RQF-15, RQF-38 a RQF-40, RQF-44, RQF-49,
DK-05, DK-06, DS-02. Base: C07 §5 y §6, C08 §2 y §5.

## Intención

Que el bot se entienda sin saber órdenes y que se pueda ver y recuperar lo guardado. Es para el MVP.

## Enfoques

| Opción | A favor | En contra |
| --- | --- | --- |
| A. Botones y mensajes claros | Poco trabajo | No se puede ver lo guardado |
| **B. A + «Mis archivos»** (elegida por el dueño) | Útil desde el primer día, sin IA | Trabajo medio |
| C. Mini aplicación dentro de Telegram | Pantalla propia | Web nueva que asegurar |

## Quién entra (C07 §5, sin cambios)

- Solo personas autorizadas, reconocidas por su número de Telegram, nunca por el nombre.
- La única forma de entrar es una invitación de la administración: un uso, vence en 24 horas.
- A un desconocido no se le responde ni se guarda lo que envía. Tras 5 invitaciones fallidas, 24 h de
  bloqueo. Solo chats privados.
- Quitar a alguien tiene efecto inmediato, también sobre botones que ya tenga en pantalla.
- **Falta hoy y se añade:** avisar a la administración cuando alguien queda bloqueado por intentos
  fallidos (C08 §5) y anotar cada invitación creada.

## Qué ve cada uno (C08 §2)

| | Administración | Miembro |
| --- | --- | --- |
| Enviar archivos | Sí | Sí |
| Mis archivos: ver y recuperar **todos los del espacio** | Sí | Sí |
| Estado | Archivos, pendientes y espacio de cada nube | Archivos y pendientes |
| Personas: invitar y quitar | Sí | No |
| Ajustes: propósito, sensible, copias | Sí | No |

El miembro recibe los permisos consultar, incorporar, corregir y exportar. Hoy el código le da solo
los dos primeros: se corrige.

## Copias: simple o doble

En ⚙️ Ajustes, solo la administración:

    💾 Cómo guardar los archivos
    ● Simple: una copia. Más espacio (unos 45 GB).
    ○ Doble: dos nubes distintas. Más seguro, la mitad de espacio (unos 22 GB).
    El cambio vale para lo que envíes desde ahora.

Vale por espacio y empieza en simple (ADR-022). Pasar a simple no borra copias ya hechas. En doble,
volver a enviar un archivo que tenía una sola copia le añade la segunda. Cada cambio queda anotado.

## Pantallas

**Menú fijo** (botones abajo, siempre visibles). Administración:
`📁 Mis archivos` `📊 Estado` / `👥 Personas` `⚙️ Ajustes`.
Miembros: `📁 Mis archivos` `📊 Estado` / `❓ Ayuda`.

**Bienvenida**

    👋 Hola, <nombre>. Soy tu archivo: mándame fotos, documentos o audios
    y los guardo cifrados.
    💡 Envía las fotos importantes como archivo para no perder calidad.

    Para empezar: ¿para qué es este espacio?        [ Después ]

Lo que se escriba se confirma: «¿Guardo “…” como propósito?» `[ ✅ Sí ]` `[ ✏️ Otro ]`.

**Al enviar:** un solo mensaje por tanda, que se actualiza.

    ⏳ Guardando 4 archivos…          ✅ Guardado: 3 fotos y 1 PDF   [ 📁 Ver ]

Si algo falla: «⚠️ No pude guardar acta.pdf todavía; lo voy a reintentar».

**Mis archivos** (los de este espacio, del más nuevo al más antiguo, de 6 en 6)

    📁 Mis archivos · 14
    [ Todo ] [ 🖼 Fotos ] [ 📄 Documentos ] [ 🎧 Audios ]
    [ 📄 acta.pdf · 11 dic ]
    [ 🖼 foto_12.jpg · 11 dic ]
    [ ◀ ]  1 / 3  [ ▶ ]

Al tocar uno, el bot lo devuelve como archivo, con su fecha y quién lo envió.

**Personas**

    👥 Personas
    • Juan · administración
    • Ana · último envío 10 dic        [ Quitar ]
    [ ➕ Invitar ]

Invitar da un enlace de un toque (`t.me/<bot>?start=<código>`, un uso, 24 h). Quitar pide confirmación.

**Estado:** cuántos archivos hay y cuántos están pendientes; la administración ve además el espacio
usado y libre en cada cuenta.

**Ajustes:** cambiar el propósito, marcar el espacio como sensible y elegir las copias.

**Perfil del bot:** descripción antes de pulsar «Iniciar» y menú de órdenes. La foto la pone el dueño.

## Reglas

- Cada botón y cada orden vuelven a comprobar quién es y qué permiso tiene; ocultar un botón no es
  la protección. Los archivos de otro espacio no existen para esa persona.
- Las órdenes actuales siguen funcionando.
- Texto sin orden: el bot explica que aún no responde preguntas y muestra el menú.

## Fuera

Buscar por contenido, preguntas con IA, borrar archivos y mini aplicación.
