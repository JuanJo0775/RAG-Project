# Bot de Telegram: interfaz y «Mis archivos»: diseño

Estado: **propuesto** (11-dic-2026). Requisitos: RQF-14, RQF-15, RQF-39, RQF-44, RQF-49, DK-06.

## Intención

Que el bot se entienda sin saber órdenes y que se pueda ver y recuperar lo guardado. Es para el MVP.

## Enfoques

| Opción | A favor | En contra |
| --- | --- | --- |
| A. Botones y mensajes claros | Poco trabajo | No se puede ver lo guardado |
| **B. A + «Mis archivos»** (elegida por el dueño) | Útil desde el primer día, sin IA | Trabajo medio |
| C. Mini aplicación dentro de Telegram | Pantalla propia | Web nueva que asegurar |

## Pantallas

**Menú fijo** (botones abajo, siempre visibles). Administración:
`📁 Mis archivos` `📊 Estado` / `👥 Personas` `⚙️ Ajustes`. Miembros: `📁 Mis archivos` `❓ Ayuda`.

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

**Estado:** cuántos archivos hay, espacio usado y libre en cada cuenta, y cuántos están pendientes.

**Ajustes:** cambiar el propósito y marcar el espacio como sensible.

**Perfil del bot:** descripción antes de pulsar «Iniciar» y menú de órdenes. La foto la pone el dueño.

## Reglas

- Cada botón vuelve a comprobar quién lo toca; los archivos de otro espacio no existen para él.
- Un desconocido sigue sin recibir respuesta.
- Las órdenes actuales siguen funcionando.
- Texto sin orden: el bot explica que aún no responde preguntas y muestra el menú.

## Fuera

Buscar por contenido, preguntas con IA, borrar archivos y mini aplicación.
