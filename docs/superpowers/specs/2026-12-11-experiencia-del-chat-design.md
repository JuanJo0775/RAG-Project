# Experiencia del chat (Entrega 2C): diseño

Estado: pendiente de aprobación (11-dic-2026). Parte de SGI-AMP-002 y de la Entrega 2A (ya en `dev`).

## Intención y por qué

Hoy el bot funciona pero se siente seco: un saludo genérico, textos planos, un mensaje nuevo por cada
toque, y un usuario nuevo que no sabe que tiene una nube repartible en espacios. JuanJo quiere que todo
sea **intuitivo, bonito y guiado**: que quien entra entienda qué tiene, cree su primer espacio con toda
su nube, y al crear otros vea cómo se reparte. Quiere usar lo que Telegram ofrece para mejorar la
experiencia, una opción de **limpiar chat**, y mejores entradas para el código del autenticador (y el PIN,
que llega en la Entrega 2B).

## Metas, no metas y antimetas

**Metas**
- Textos con formato (títulos, cifras, citas) y un solo mensaje que se edita al navegar con botones.
- Introducción guiada para la persona nueva, en pasos cortos, que termina con su primer espacio creado.
- Crear otro espacio muestra el reparto antes y después (barras de uso por espacio) y pide confirmar.
- «🧹 Limpiar chat» y el indicador «escribiendo…» al trabajar.
- Teclado numérico en el chat para el código del autenticador, reutilizable para el PIN de la Entrega 2B.

**No metas** (quedan fuera de esta entrega)
- Mini App web, emojis personalizados, stickers propios e imágenes generadas (los bots no pueden usar
  emojis personalizados sin pagar; una Mini App es un proyecto aparte).
- Solicitudes de acceso, límite de usuarios y la pantalla de PIN/TOTP para usuarios (Entrega 2B); aquí
  solo queda listo el componente de entrada.

**Antimetas** (fallaría aunque «funcione»)
- Que un código de seguridad quede en el historial del chat o viaje en un texto que alguien pueda reenviar.
- Que un texto con símbolos (un nombre de espacio con `<` o `&`) rompa el mensaje o inyecte formato.
- Que borrar el chat borre algo que no es del chat (archivos, datos) o deje a la persona sin menú.

## Approaches

- **A. Mejorar el chat actual (elegida por JuanJo):** formato HTML de Telegram, edición del mismo mensaje,
  barras de uso con emojis, introducción por pasos, limpiar chat, teclado numérico. Sin tecnología nueva.
- **B. Además una Mini App web:** más vistosa; exige construir y asegurar una página servida por el mismo
  proceso. Descartada por ahora; queda como entrega futura.
- **C. Solo texto plano mejorado:** poco trabajo pero no cambia el aspecto. Descartada.

## Diseño

**Formato.** El puerto `Canal` admite texto con un subconjunto de HTML de Telegram (`<b>`, `<i>`,
`<blockquote>`, `<code>`). Una función `esc()` en dominio escapa todo texto de personas (nombres, nombres de
espacio). El adaptador envía con `parse_mode=HTML`. Los textos fijos usan títulos en negrita y cifras en
`<code>`; las pruebas existentes se ajustan a lo visible, no a las etiquetas.

**Un mensaje que se edita.** Cuando una pantalla nace de un toque de botón, se edita el mensaje del toque en
vez de enviar otro; cuando nace de un texto o de un comando, se envía uno nuevo. Ya existe `Canal.editar`
(la lista de archivos lo usa). Si Telegram rechaza editar (mensaje viejo o idéntico), se envía uno nuevo.

**Barras de uso.** Una función pura `barra(ocupado, tamano, ancho=10) -> str` produce `🟩🟩🟩⬜⬜…` (rojo
desde 90 %). Se usa en Estado y en Espacios.

**Introducción (persona nueva, tras canjear su invitación).**
1. Bienvenida corta: qué es el bot y qué guarda (cifrado), con botón «Siguiente».
2. «Tienes **5 GB** de nube. Puedes dividirlos en espacios (Personal, Trabajo…). Empecemos por el primero»
   y pide el nombre del primer espacio (botón «Usar “Mi espacio”» como atajo).
3. Se renombra el primer espacio (ya existe con **toda** la asignación, como hoy) y se confirma con la
   tarjeta de reparto: nombre, tamaño, barra, y cómo enviar su primer archivo.
La persona puede saltar la introducción («Ahora no»); `/start` la puede repetir. Queda un indicador
`introduccion_vista` por usuario para no repetirla sola.

**Crear otro espacio con reparto automático.** Hoy falla si la asignación está toda repartida. Nuevo flujo:
1. 📂 Espacios → ➕ Nuevo espacio → elige tamaño entre lo que se puede liberar.
2. Pide el nombre.
3. Muestra la vista previa: «Personal 5 GB → 3 GB · Trabajo 2 GB (nuevo)» con barras, y pide confirmar.
4. Al confirmar, en una sola transacción reduce el espacio que más espacio libre tiene (nunca por debajo de
   lo ocupado ni de lo reservado) y crea el nuevo. Si no hay de dónde liberar, lo dice y ofrece borrar o
   vaciar uno. La regla de cuánto se puede liberar es una función pura en dominio.

**Limpiar chat.** «🧹 Limpiar chat» (en Ajustes y como comando `/limpiar`) pide confirmar y borra los
mensajes recientes de la conversación pidiendo a Telegram borrar en bloque los identificadores anteriores
al actual (hasta unos 500, en lotes de 100; los inexistentes se ignoran). No guarda ningún identificador.
Telegram solo deja borrar mensajes de las últimas 48 horas: lo dice con claridad. Al terminar envía un
mensaje nuevo con el menú. No toca archivos ni datos.

**Entrada del código por teclado numérico.** Cuando se pide un código (autenticador hoy, PIN en 2B) se envía
un mensaje con `🔒 ● ● ○ ○ ○ ○` y un teclado 1-9, 0, ⌫ y ✖. Cada toque edita el mismo mensaje; al sexto dígito
se valida solo. Los dígitos se guardan en el servidor (`sesion.pendiente`), nunca en los datos del botón ni
en el chat. Al terminar, el mensaje se edita a «✅» o «❌ código incorrecto» y el teclado desaparece. Se sigue
aceptando escribir el código (y se borra ese mensaje), como hoy. Bloqueo tras 5 fallos y sesión de 15 min
no cambian.

**Extras.** `sendChatAction: typing` mientras se guarda un archivo o se depura; textos actualizados de la
descripción del bot y de `setMyCommands` (incluye `/limpiar`).

## Decisiones que tomé yo (JuanJo puede cambiarlas)
- El teclado numérico es el modo principal, y escribir el código sigue funcionando como respaldo.
- Los dígitos del teclado viven en el servidor, no en el botón (más seguro; cuesta una escritura por toque).
- Limpiar chat usa el borrado por rangos de identificadores, sin guardar ids: no gasta base de datos.
- La reducción automática toma del espacio con más espacio libre, y siempre se confirma antes.
- La introducción se puede saltar y se puede repetir con `/start`.
- Se entrega en dos PR: «forma» (formato, edición, barras, limpiar chat, teclado) y «espacios»
  (introducción y reparto al crear). Comparten el componente de formato.

## Qué se deja al constructor
Nombres de funciones y pantallas, textos exactos en español, ancho de las barras, orden de las pruebas y si
el formato se aplica pantalla por pantalla o de golpe; todo respetando la arquitectura por puertos
(`tests/unit/test_arquitectura.py`).

## Verificación
Pruebas unitarias de `esc`, `barra`, regla de liberar espacio y del teclado (incluye el bloqueo por fallos);
integración del reparto atómico; prueba extremo a extremo de una persona nueva (introducción, primer
espacio, segundo espacio con reducción, limpiar chat). `harness verify` y la suite completa en verde.
