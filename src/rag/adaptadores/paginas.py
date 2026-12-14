"""Páginas públicas: qué es el proyecto y qué hace con los datos.

Si cambia lo que el sistema hace con los datos, se cambia aquí antes de publicarlo.
"""

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title>
<style>
  body {{ font-family: system-ui, sans-serif; line-height: 1.6; max-width: 42rem;
         margin: 0 auto; padding: 2rem 1rem; }}
  h1 {{ line-height: 1.2; }}
</style>
</head>
<body>
{cuerpo}
</body>
</html>
"""

INICIO = PLANTILLA.format(
    titulo="RAG-Project",
    cuerpo="""
<h1>RAG-Project</h1>
<p>Sistema para recibir, conservar, organizar y volver a encontrar información: fotos, documentos y
notas que sus usuarios invitados le envían. Es un proyecto personal, sin fines comerciales y todavía
<strong>en construcción</strong>.</p>
<p><a href="/privacidad">Política de privacidad</a> ·
<a href="https://github.com/JuanJo0775/RAG-Project">Código fuente</a></p>
""",
)

PRIVACIDAD = PLANTILLA.format(
    titulo="Política de privacidad · RAG-Project",
    cuerpo="""
<h1>Política de privacidad</h1>
<p>RAG-Project es un proyecto personal, sin fines comerciales y en construcción. Solo lo usan las
personas que su administrador invita. Última actualización: 11 de diciembre de 2026.</p>

<h2>Qué datos trata</h2>
<ul>
  <li>Los archivos y mensajes que una persona invitada le envía.</li>
  <li>El identificador y el nombre de esa persona en el canal de mensajería.</li>
  <li>Un historial de acciones (qué se hizo y cuándo). Los registros técnicos no llevan el
      contenido de documentos ni de mensajes.</li>
</ul>

<h2>Para qué</h2>
<p>Únicamente para conservar, organizar, buscar y devolver esa información a quienes pertenecen al
mismo espacio de trabajo. No se vende, no se usa para publicidad ni se comparte con otras
personas.</p>

<h2>Dónde se guarda</h2>
<ul>
  <li>Los archivos originales se cifran antes de salir y se guardan en Google Drive, MEGA, Box o
      Koofr, en cuentas dedicadas al proyecto, y las segundas copias pueden ir a un canal privado de
      Telegram. Esos proveedores solo reciben datos cifrados.</li>
  <li>El servicio y su base de datos funcionan en Render y Neon, en Estados Unidos.</li>
</ul>

<h2>Acceso a Google Drive</h2>
<p>La aplicación pide solo el permiso <code>drive.file</code>: puede crear, leer y borrar los
archivos que ella misma crea, y no ve el resto de la unidad. Usa ese acceso únicamente para
guardar y
recuperar sus propias copias cifradas, conforme a la
<a href="https://developers.google.com/terms/api-services-user-data-policy">Política de datos de
usuario de los servicios de las API de Google</a>, incluidos los requisitos de Uso Limitado. El
permiso se puede retirar en cualquier momento desde
<a href="https://myaccount.google.com/permissions">la cuenta de Google</a>.</p>

<h2>Inteligencia artificial</h2>
<p>Para que puedas encontrar las cosas por lo que dicen, el sistema envía a la inteligencia
artificial de Google (API de Gemini) las fotos, documentos, audios y notas que se le mandan:
de ellos obtiene una descripción, un resumen o la transcripción. Un audio o una imagen de más
de 20 MB se sube a Google para que los lea y se borra al terminar (Google los borra solo a las
48 horas si algo falla). En el nivel gratuito,
<strong>Google puede hacer que personas revisen lo enviado y usarlo para mejorar sus
productos</strong>. No envíes aquí
lo que no quieras que ocurra así.</p>
<p>Para organizar lo enviado, también se le mandan los nombres de los archivos, lo que escribes
al enviarlos, el propósito del espacio y los temas que ya existen en él; con eso propone un título,
una fecha y temas, que se guardan en la base de datos.</p>
<p>Lo que está en un espacio marcado como sensible <strong>no se envía</strong>. Marcarlo es
responsabilidad de quien usa el espacio y solo vale para lo que todavía no se ha enviado.</p>
<p>De los audios se guarda la transcripción y <strong>se borra el audio</strong> cuando dos lecturas
independientes coinciden y cubren toda su duración; si no, se conserva. El texto que se obtiene de
tus archivos se guarda en la base de datos, separado de los originales cifrados.</p>

<h2>Chats de inteligencia artificial que conectes</h2>
<p>Si conectas tu propio chat (Claude, ChatGPT u otro), o subes a uno el archivo de fuentes, ese
chat lee lo guardado en ese espacio y <strong>lo que lee pasa a la empresa que lo ofrece</strong>,
con sus propias condiciones. No puede cambiar ni borrar nada por sí solo: como mucho propone un
cambio, que se hace únicamente si tú lo confirmas en el bot. No recibe nada marcado como sensible, y
el acceso se quita cuando quieras desde el bot.</p>

<h2>Conservación y derechos</h2>
<p>La información se conserva hasta que se pida borrarla. Cada persona puede pedir conocer, corregir
o borrar sus datos (en Colombia, Ley 1581 de 2012). Para hacerlo, habla con quien te invitó o abre
una solicitud en
<a href="https://github.com/JuanJo0775/RAG-Project/issues">el repositorio del proyecto</a>. Las
solicitudes allí son públicas: no escribas datos personales en ellas.</p>
<p><a href="/">Volver al inicio</a></p>
""",
)
