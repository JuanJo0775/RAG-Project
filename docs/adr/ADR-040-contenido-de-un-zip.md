# ADR-040 · Cada archivo de un ZIP es contenido del ZIP, no un archivo aparte

- **Estado:** Aceptado
- **Fecha:** 2026-12-13
- **Fuente:** RQF-12; C04 §6

- **Contexto:** de un ZIP solo quedaba un texto con todo junto, sin decir de qué archivo era cada cosa.
- **Decisión:** una tabla `contenido` guarda nombre y texto de cada archivo que trae, ligada al ZIP. La búsqueda sigue por el texto del ZIP; el bot y los chats de IA nombran el archivo de dentro. Recuperar entrega el ZIP.
- **Descartadas:** un `archivo` por cada uno (duplica copias en la nube y cuota); deducirlo de los títulos del texto (se confunde con los títulos de los propios documentos).
- **Consecuencias:** los ZIP ya analizados siguen como estaban hasta que se vuelvan a enviar. Temas y fechas siguen siendo del ZIP entero.
