# SGI-BASE-001 · Capítulo 7: Interfaz y canal

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 7 — Interfaz y canal |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 11, 14.1 |

## 1. Propósito y alcance

Define cómo se comunica el usuario con el sistema: cómo llegan los mensajes, qué límites impone el canal, cómo se identifica y administra a los remitentes y cómo se ven preguntas, avisos y entregas.

- **Canal candidato:** Telegram (11.1), tratado como adaptador reemplazable (11.2).
- **Entradas:** C02 (enlaces temporales), C03 (hasta 5 archivos sueltos), C04 (avisos "recibido" y "organizado"), C05 (preguntas agrupadas, AC-19).

## 2. Separación entre canal y núcleo

El adaptador solo traduce mensajes; ninguna regla del núcleo vive en él.

| Mensaje normalizado (entrada) | Contenido |
| --- | --- |
| Origen | Canal, conversación, identificador del mensaje |
| Remitente | Identificador estable del usuario en el canal |
| Texto | El texto, si lo hay |
| Adjuntos | Tipo, nombre, tamaño, forma de descarga y si el canal lo recomprimió |
| Respuesta a | Pregunta o mensaje anterior del sistema al que responde |
| Fecha | Cuándo lo envió el usuario |

| Respuesta del núcleo (salida) | Cómo la muestra el adaptador |
| --- | --- |
| Aviso | Mensaje breve |
| Pregunta con opciones | Mensaje con botones, más respuesta libre |
| Archivos (1 a 5) | Un envío por archivo, o un álbum si son fotos |
| Paquete o enlace temporal | ZIP o mensaje con enlace y vencimiento |
| Respuesta con citas | Texto con las fuentes al final |

Agregar otro canal (11.4) es escribir otro adaptador.

## 3. Recepción y retención del canal

Telegram guarda los mensajes pendientes de entregar al bot como máximo 24 horas.

- **Requisito para C09:** recuperar el servicio activo en menos de 24 horas ante cualquier caída, con alertas a los 15 minutos sin recibir.
- **Confirmar solo lo registrado:** el adaptador confirma un mensaje al canal solo después de que E1 (C04) lo registró; un reenvío se descarta por idempotencia.
- **Modo de recepción:** consulta periódica o notificación; la consulta periódica no exige exponer el servicio a internet. Se decide en C09.
- **El canal no es almacenamiento (11.3).**

## 4. Límites de archivos y calidad de las fotos

| Modo de conexión | Descarga de archivos del usuario | Envío al usuario |
| --- | --- | --- |
| Servicio público del canal | Hasta 20 MB | Hasta 50 MB |
| Servidor propio en modo local | Sin límite de tamaño | Hasta 2000 MB |

### Servidor propio del canal (incluido en el piloto)

```text
Telegram (nube de Telegram)
        │
        v
Máquina siempre encendida
  ├── Servidor del canal en modo local  ← habla con Telegram y descarga los archivos
  └── Servicio activo (núcleo)          ← habla solo con el servidor del canal, dentro de la máquina
```

- No es un servidor aparte: corre en la misma máquina que el servicio activo.
- Requiere un identificador y una clave de aplicación obtenidos gratis en my.telegram.org con la cuenta del administrador, más el token del bot.
- Se instala con imágenes de contenedor listas, en la misma unidad de despliegue que el servicio activo (C09).
- Cambio inicial único: el bot se desconecta del servicio público para pasar al servidor propio.
- No se expone a internet; no hay que abrir puertos.
- Deja los archivos en una carpeta local; el núcleo los toma como temporales y los borra al confirmar dos copias.
- Si falla, el adaptador puede volver al servicio público (límite de 20 MB) sin cambiar el núcleo.

**Advertencia de costo (acordado 04-dic-2026):** las opciones "gratuitas" en la nube piden tarjeta para verificar la cuenta y cobran si se supera el límite gratuito. Como referencia: Oracle Cloud ofrece máquinas Arm gratuitas, con el cupo gratuito reducido en junio de 2026 de 4 a 2 OCPU y de 24 a 12 GB de memoria; Google Cloud ofrece una máquina e2-micro gratuita al mes en algunas regiones de Estados Unidos con 30 GB de disco, probablemente corta para el procesamiento. C09 debe evaluar cada opción por costo mensual real, exigencia de tarjeta, riesgo de cobro inesperado y cómo se limita, y esfuerzo de mantenimiento, e incluir una alternativa sin tarjeta: un equipo pequeño siempre encendido en casa, con compra única y consumo eléctrico bajo, que depende de la conexión del hogar.

### Calidad de las fotos

- Enviada "como foto" llega recomprimida; "como archivo", con sus bytes originales.
- El sistema conserva lo que recibe y registra si fue recomprimida.
- Se recomienda una sola vez, en la bienvenida, enviar como archivo las evidencias importantes (AC-19).
- Si llega la misma foto después como archivo, esa pasa a ser el original y la recomprimida queda como *posible duplicado de*.

## 5. Autenticación y administración de usuarios

Remitentes identificados por su identificador numérico en el canal, nunca por su nombre visible (14.1). La lista de autorizados vive en el sistema y se administra desde el bot.

| Rol | Qué puede hacer |
| --- | --- |
| Administrador | Todo lo de un miembro, más invitar, revocar y ver usuarios y espacios |
| Miembro | Enviar, consultar y pedir resultados en los espacios asignados, con los permisos de C08 |

1. **Primer administrador:** su identificador se fija en la configuración al instalar; único que entra sin invitación.
2. **Invitar:** /invitar con el espacio; el bot devuelve un código de un solo uso que vence en 24 horas.
3. **Unirse:** el invitado envía /start con el código; queda registrado su identificador y se avisa al administrador.
4. **Revocar:** /revocar deja de atenderlo de inmediato; sus envíos anteriores se conservan con su procedencia.
5. **Ver:** /usuarios lista usuarios, roles, espacios y última actividad.

- Mensajes de desconocidos: no se procesan ni se guardan; solo se registra fecha e identificador.
- Única respuesta posible a un desconocido: /start con código ("código no válido" si falla).
- Tras 5 códigos fallidos, bloqueo de 24 horas.
- Solo conversaciones privadas en el piloto.
- El acceso va ligado a la cuenta de Telegram, no al teléfono; si la cuenta cae en otras manos, se revoca.

## 6. Interacción

Lenguaje natural; los comandos son atajos opcionales.

| Mensaje | Cuándo | Ejemplo |
| --- | --- | --- |
| Bienvenida | Primera vez o al crear un espacio | Pide la descripción del propósito del espacio y recomienda enviar evidencias como archivo |
| Recibido | Al conservar | "Recibido: 3 fotos y 1 PDF" |
| Organizado | Al cerrar el contexto | "Guardado · castellano · taller · actividad del 12-jul" |
| Pregunta | Solo ante bloqueo o algo que no cuadra | "¿Esta planeación reemplaza la de julio?" con botones |
| Entrega | Respuesta a consulta o encargo | Archivos, paquete o respuesta citada, con criterios usados |
| Alerta | Fallo que afecta al usuario | "El video no se admite" |

- Preguntas con botones y respuesta libre; agrupadas; nunca bloquean; recordatorio único a los 7 días.
- Atajos: /pendientes, /deshacer (última clasificación automática), /depurar (AC-15), /estado; y para el administrador /invitar, /revocar, /usuarios.
- Responder citando un mensaje anterior aplica la corrección a ese elemento concreto.

## 7. Métricas y decisiones

| Métrica | Meta obligatoria |
| --- | --- |
| Mensajes de remitentes autorizados registrados mientras el servicio está activo | 100 % |
| Mensajes de desconocidos procesados | 0 |
| Tiempo hasta el aviso "recibido" | ≤ 30 segundos para envíos de hasta 20 MB |
| Archivos aceptados por el canal que llegan al sistema | 100 % |
| Entregas completas | 100 % |

| Id | Decisión | Base |
| --- | --- | --- |
| DK-01 | El canal es un adaptador de mensajes normalizados. | 11.2 |
| DK-02 | Confirmar al canal solo lo registrado; tolerancia de 24 horas. | 11.3 |
| DK-03 | Servidor propio del canal en modo local, en la misma máquina que el servicio activo, sin exponerse a internet; vuelta al servicio público si falla. | Acordado 04-dic-2026 |
| DK-04 | Se registra si una foto fue recomprimida; recomendación única de enviar evidencias como archivo. | Sección 4 |
| DK-05 | Identificador numérico; roles administrador y miembro; ingreso por código de invitación de un uso; bloqueo tras 5 intentos; solo conversaciones privadas. | Acordado 04-dic-2026 |
| DK-06 | Lenguaje natural, botones en preguntas, atajos opcionales. | Sección 6 |
| DK-07 | El alojamiento se evalúa en C09 por costo real, tarjeta, riesgo de cobro y mantenimiento, con una alternativa sin tarjeta. | Acordado 04-dic-2026 |

## Fuentes

- Telegram, FAQ de bots: https://core.telegram.org/bots/faq.md
- Servidor del API de bots (repositorio oficial): https://raw.githubusercontent.com/tdlib/telegram-bot-api/master/README.md
- Límites de archivos de bots: https://fast.io/resources/telegram-file-size-limit/
- Oracle Cloud, cambio del cupo gratuito (InfoQ): https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/
- Google Cloud, nivel gratuito de Compute Engine: https://cloud.google.com/free/docs/compute-getting-started
