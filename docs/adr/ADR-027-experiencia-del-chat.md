# ADR-027 · Experiencia del chat: formato, teclado numérico, limpieza y reparto

- **Estado:** Aceptado
- **Fecha:** 2026-12-11
- **Fuente:** SGI-AMP-002; petición de la persona al probar el bot

- **Contexto:** el bot respondía con texto plano, cada toque dejaba un mensaje nuevo, el código de Control quedaba escrito en el chat hasta que se borraba y crear un segundo espacio obligaba a reducir antes el primero a mano.
- **Decisión:**
  - El puerto del canal admite un formato mínimo (negrita y código en HTML); lo que escribe una persona se escapa. Si Telegram rechaza las etiquetas, se reenvía como texto. Un toque edita su mismo mensaje.
  - El código de 6 dígitos se marca en un teclado de botones; los dígitos se guardan en el servidor (`sesion.pendiente`), en una sola sentencia, y el chat solo muestra círculos. Escribir el código sigue funcionando.
  - «Limpiar chat» borra hacia atrás desde el mensaje del botón, en lotes, sin guardar ids de mensajes, y avisa de que Telegram solo deja borrar las últimas 48 horas. No toca archivos.
  - Quien entra por primera vez recibe una introducción y pone nombre a su primer espacio, que conserva toda su nube. Al crear otro que no cabe, se reduce el de más holgura sin bajar de lo guardado ni de 100 MB, se enseña cómo queda y se pide confirmación.
- **Descartadas:** Mini App con teclado propio (por ahora: más piezas que publicar y mantener); guardar los ids de todos los mensajes; llevar los dígitos en el `callback_data` del botón; repartir siempre a partes iguales.
- **Consecuencias:** los textos llevan etiquetas y hay que escapar lo ajeno; lo anterior a 48 horas se queda en el chat; el reparto se calcula y se aplica en una transacción con el usuario bloqueado.
- **Origen:** RQF-62, RQF-66, RNF-45, SGI-AMP-002.
