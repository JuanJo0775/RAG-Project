# ADR-054: Box y Google se conectan desde el celular

- **Fecha:** 14-dic-2026
- **Estado:** aceptada

## Contexto

La consola de desarrollador de Box no dejó guardar la dirección de vuelta en una cuenta personal,
y la vía alterna (ADR-052, adición) exigía un computador. Conectar una nube debe poder hacerse
entero desde el bot.

## Decisión

- **Box:** el servidor ejecuta `rclone authorize box`, que usa la aplicación que trae rclone. La
  página muestra el enlace; al conceder, el navegador queda en `127.0.0.1` (no carga) y la persona
  pega esa dirección. El servidor la entrega al rclone que está escuchando.
- **Google:** con una credencial propia de tipo escritorio, mismo gesto de pegar, sin registrar
  ninguna dirección. La aplicación compartida de rclone para Google no se usa (cuota).
- De lo pegado solo se leen `code` y `state`; el servidor nunca llama a la dirección pegada.
- Sustituye a pegar el permiso sacado en un computador.

## Consecuencias

- Hay que copiar una dirección de la barra del navegador: un paso raro, pero sin registrar nada.
- El código de Box dura unos 30 segundos: la página lo avisa antes de abrir el enlace.
- Un proceso de rclone queda escuchando dentro del servidor como mucho 10 minutos, uno a la vez.
- Si rclone cambia su aplicación de Box o la retira, queda la vía de la aplicación propia.
