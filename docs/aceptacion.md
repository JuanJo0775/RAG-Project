# Guion de aceptación y piloto

Para recorrer el sistema completo antes de darlo por aceptado (AC-18). Lo hacen dos personas,
cada una desde su celular o computador: **A** (administra) y **B** (invitada). Use documentos que no
importe perder; el sistema no borra nada sin pedir confirmación.

Marque cada paso con ✅ o ❌. De un ❌ anote qué hizo, qué esperaba y qué pasó.

## 1. Recorrido (una vez, unos 40 minutos)

### Entrar

| # | Quién y qué hace | Debe pasar | Requisitos |
| --- | --- | --- | --- |
| 1 | A: 👥 Compartir, o en 🛡 Control invita a una persona nueva, y le manda el enlace a B | B entra con el enlace; un segundo uso no sirve | RQF-38, RQF-62 |
| 2 | B: sigue la introducción y nombra su espacio | El bot pregunta para qué es el espacio | RQF-15 |
| 3 | B: 📊 Estado | Ve cuánta nube tiene | RQF-40 |

### Guardar

| # | Quién y qué hace | Debe pasar | Requisitos |
| --- | --- | --- | --- |
| 4 | A: envía un Word, una foto como archivo y una nota de voz | "Recibido" en menos de 30 s y después el resumen de lo organizado | RQF-02, RQF-07, RNF-11 |
| 5 | A: envía un ZIP con dos documentos | Luego, al buscar algo de uno, dice de qué archivo de dentro es | RQF-12 |
| 6 | A: reenvía el mismo Word | No se duplica | RQF-03 |
| 7 | A: responde al aviso de organizado con "fue el 10 de julio" | Confirma la corrección | RQF-19 |

### Buscar y entender

| # | Quién y qué hace | Debe pasar | Requisitos |
| --- | --- | --- | --- |
| 8 | A: escribe un tema, un mes y un tipo ("fotos de julio") | Devuelve lo que toca | RQF-24, RQF-25 |
| 9 | A: toca un resultado y después 📥 Original | Ve la ficha; recibe el original, igual al enviado | RQF-28, RNF-19 |
| 10 | A: envía una versión corregida del Word y dice que reemplaza al anterior | "historial de …" muestra qué cambió y cuál vale | RQF-27 |
| 11 | A: envía dos documentos con fechas distintas para lo mismo | Pregunta cuál vale, o lo deja en /pendientes | RQF-20, RQF-41 |

### Informes e IA

| # | Quién y qué hace | Debe pasar | Requisitos |
| --- | --- | --- | --- |
| 12 | A: "hazme el informe de julio" | Llega en Word y PDF, con fuentes | RQF-31, RQF-32 |
| 13 | A: 📂 Espacios → ⚙️ Este espacio → 🔌 Conectar una IA, y lo conecta en Claude, ChatGPT u opencode | El chat responde citando documento y fecha | RQF-37 |
| 14 | En ese chat: "hazme un informe con lo del taller" | Usa lo vigente y señala lo que no coincide | RQF-27, RQF-37 |

### Cuidar lo guardado

| # | Quién y qué hace | Debe pasar | Requisitos |
| --- | --- | --- | --- |
| 15 | A: /pin, crea uno y después intenta borrar un espacio | Pide el PIN | RQF-68 |
| 16 | B: /ajustes e /invitar en el espacio compartido de A | Le dice que eso lo hace la administración | RQF-50 |
| 17 | A: /sensible sí, envía un documento, y /sensible no | Lo guarda sin leerlo con IA | RQF-49 |
| 18 | A: /exportar | Recibe los datos del espacio | RQF-47 |
| 19 | A: 🗑 Borrar en una ficha, y después ⚙️ Ajustes → 🗂 Archivos borrados | Desaparece de todo y se puede recuperar | RQF-70 |
| 20 | B: intenta borrar algo que envió A | No puede | RQF-70 |
| 21 | A: 📁 Mis archivos → Por tema → ✏️ Renombrar tema, y pone el nombre de otro | Pregunta si los une | RQF-71 |
| 22 | A: ⚙️ Ajustes → ✏️ Nombre | El espacio queda con el nombre nuevo | RQF-72 |
| 23 | A: en una ficha, 🔒 Marcar sensible, y pregunta por ello desde el chat de IA | El chat no lo ve | RQF-73 |
| 24 | A: en una ficha, 📦 Mover a otro espacio | Aparece allí y aquí queda en la papelera | RQF-74 |
| 25 | A: en el chat de IA, "cámbiale el título a …" | Llega al bot la propuesta; solo cambia al tocar Sí | RQF-75 |
| 26 | A: crea otra clave, la usa en un chat y luego la renueva | El bot avisa; solo ese chat pierde el acceso | RQF-76 |
| 27 | A: en el chat de IA pide un informe en PDF con la evidencia fotográfica | El chat da el enlace y el PDF trae la foto pegada, aunque su nombre no diga nada | RQF-77 |
| 28 | A: en el chat de IA adjunta su guía o su skill, pide el informe en Word y el archivo de donde salió una cifra | Sigue la guía en contenido y diseño (sin guía, el estilo por defecto) y da el enlace del original | RQF-32, RQF-77 |
| 29 | A: 🛡 Control → ☁️ Nubes → ➕ Conectar Koofr, y escribe la contraseña de aplicación en la página | Aparece la nueva nube con su tamaño; el enlace no vuelve a servir | RQF-78 |
| 30 | A: con dos chats conectados, 🔌 Conectar una IA → ⛔ Desconectar uno | Ese deja de leer; el otro sigue igual | RQF-79 |
| 31 | A: 🛡 Control → ☁️ Nubes → ➕ Conectar Telegram, y publica el código en un canal privado con el bot de administrador; luego pone un espacio en doble copia | El bot confirma; la segunda copia aparece en el canal y en Nubes como «en segundas copias» | RQF-80 |
| 32 | A: 🛡 Control → ☁️ Nubes → ⛔ Desconectar una nube con archivos, y confirma | Queda «saliendo», el bot avisa al terminar y los archivos se siguen abriendo | RQF-81 |
| 33 | A: 🛡 Control → ☁️ Nubes → ➕ Conectar MEGA, con el correo y la contraseña en la página | Aparece rag-mega con su tamaño | RQF-82 |
| 34 | A: 🛡 Control → ☁️ Nubes → ➕ Conectar Box (o Google Drive), registra la dirección de vuelta en tu aplicación y autoriza | La página dice que quedó conectada y la nube aparece en la lista | RQF-83 |

## 2. Piloto (4 semanas)

Usen el bot con su material real, sin forzarlo. Una vez por semana anoten:

| Qué contar | Meta | Requisito |
| --- | --- | --- |
| Archivos enviados | Llegar a 100 en las 4 semanas | — |
| Organizados con el tema equivocado | menos de 1 de cada 10 | RNF-05 |
| Fechas equivocadas cuando el documento la decía | menos de 1 de cada 20 | RNF-05 |
| Temas repetidos con otro nombre | menos de 1 de cada 20 | RNF-06 |
| Preguntas del bot por envío | 1 o menos en promedio | RNF-18 |
| Búsquedas en las que lo buscado salió primero | 9 de cada 10 | RNF-01 |
| Informes que sirvieron sin rehacerlos | 8 de cada 10 | RNF-10 |
| Cosas que quisieron hacer y no encontraron cómo | anotarlas todas | — |

Al final, con esa tabla se decide qué mejorar y si hace falta algo más que el bot.

## 3. Antes de empezar

- Guarde en un gestor de contraseñas la clave maestra y la conexión de la base.
- Haga un respaldo y **pruebe recuperarlo** ([respaldo.md](respaldo.md)): mientras haya una sola copia
  en la nube, es la segunda.
