# ADR-034: El PDF se genera con fpdf2

**Fecha:** 2026-12-12. **Estado:** aceptada. Sustituye a WeasyPrint en ADR-013.

## Contexto

ADR-013 preveía WeasyPrint. Necesita bibliotecas de sistema (Pango) que en Windows se instalan
aparte y engordan la imagen. Los informes llevan títulos, párrafos, fotos y una lista de fuentes.

## Decisión

`fpdf2`, solo Python, autorizada por la persona. El PDF se arma desde el mismo informe verificado
que el Word, con las letras de base del formato (juego de caracteres de Windows).

## Consecuencias

- Sin instalar nada en el sistema; la misma salida en local, CI y Render.
- Un carácter fuera de ese juego (por ejemplo un emoji) sale como «?»; el Word lo conserva.
- No hay plantillas en HTML: las de la entrega de plantillas irán sobre Word.
