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
personas que su administrador invita. Última actualización: 7 de diciembre de 2026.</p>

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
  <li>Los archivos originales se cifran antes de salir y se guardan en dos proveedores distintos
      entre Google Drive, MEGA y Box, en cuentas dedicadas al proyecto. Esos proveedores solo
      reciben
      datos cifrados.</li>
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
<p>El sistema todavía no envía contenido a ningún proveedor. Cuando incorpore la interpretación
automática, enviará a proveedores externos de inteligencia artificial las partes necesarias para
entender y buscar la información. Algunos niveles gratuitos permiten que personas del proveedor
revisen lo enviado. Lo que se marque como sensible solo irá a proveedores que no lo permitan:
marcarlo
es responsabilidad de quien lo envía.</p>

<h2>Conservación y derechos</h2>
<p>La información se conserva hasta que se pida borrarla. Cada persona puede pedir conocer, corregir
o borrar sus datos (en Colombia, Ley 1581 de 2012). Para hacerlo, habla con quien te invitó o abre
una solicitud en
<a href="https://github.com/JuanJo0775/RAG-Project/issues">el repositorio del proyecto</a>. Las
solicitudes allí son públicas: no escribas datos personales en ellas.</p>
<p><a href="/">Volver al inicio</a></p>
""",
)
