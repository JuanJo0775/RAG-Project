# I1 (segunda parte) · Recibir por Telegram: diseño

Estado: **propuesto** (08-dic-2026). Requisitos: RQF-01 a RQF-04, RQF-09, RQF-14 ("recibido"), RQF-15,
RQF-38 a RQF-40, RQF-43, RQF-49, RNF-11, RNF-27. Base: C07, SDD §7 y §10, DK-01 a DK-06.

## Intención

Que una persona autorizada mande una foto, un PDF o un audio al bot y reciba "Recibido" solo cuando
el original está cifrado y verificado en dos proveedores. Se construye y prueba con un Telegram
simulado; el bot real solo hace falta para la prueba final.

## Enfoques para conservar después de recibir

| Opción | A favor | En contra |
| --- | --- | --- |
| A. Todo dentro de la llamada de Telegram | Sin cola | Subidas lentas agotan la espera; Telegram reenvía |
| **B. Registrar, responder y procesar con una tarea guardada en la base** (elegida) | Sobrevive reinicios; reintenta | Adelanta de I2 la tabla de tareas |
| C. Tarea solo en memoria | Mínima | Un reinicio pierde el envío |

## Diseño

- **Entrada:** `POST /telegram`, solo si hay token; exige el secreto que Telegram envía en la cabecera.
  El adaptador traduce a un mensaje normalizado (C07 §2); las reglas viven en `aplicacion`.
- **Recepción:** se guarda `recepcion` (única por canal, conversación y mensaje) y su `tarea` en una
  transacción, y recién entonces se responde a Telegram.
- **Trabajador:** en el mismo proceso. Lo despierta cada mensaje y el arranque, y programa el
  siguiente reintento (1, 5, 15, 60 min y luego cada 6 h). **No consulta la base en bucle:** agotaría
  las horas gratuitas de Neon. Si Render se duerme, el reintento pendiente espera al siguiente
  despertar (el latido externo es de I6).
- **Conservar:** descarga a un temporal, `Almacen.conservar`, "Recibido: …", borra el temporal.
- **Personas:** el primer administrador es `RAG_ADMIN_TELEGRAM_ID`; su primer `/start` crea el espacio
  y pide el propósito. `/invitar` (código de un uso, 24 h, guardado como huella), `/revocar`,
  `/usuarios`, `/sensible`. A desconocidos solo se les responde a `/start código`; 5 fallos bloquean
  24 h. Solo chats privados.
- **Límites:** hasta 20 MB (API pública, ADR-018); videos y archivos mayores se rechazan con aviso;
  se anota si la foto llegó recomprimida.
- **Acceso entre espacios (ADR-020, por escribir):** saber a qué espacio pertenece quien escribe y
  tomar la siguiente tarea ocurre antes de conocer el espacio. Habrá un único módulo de sistema para
  esas dos consultas; todo lo demás sigue dentro de `en_espacio`.
- **En Render:** la clave maestra en `RAG_CLAVE_MAESTRA` y `rclone.conf` como archivo secreto (los
  pone la persona). En el primer arranque se copia, cifrado, a la base, que pasa a ser la fuente,
  porque Box cambia su permiso en cada renovación. rclone 1.76.0 entra en la imagen.
- **Dependencia:** `httpx` pasa de desarrollo a producción, para hablar con Telegram.

## Fuera de esta parte

Entender el contenido, elementos y versiones (E3 y E4 se pasan a I2: ningún requisito de I1 los pide
y la intención necesita IA), consultas y botones.
