# ADR-037: El tope de IA se estima por lo alto y frena lo de fondo

**Fecha:** 2026-12-13. **Estado:** aceptada. Concreta DO-07 y C09 §6.

## Contexto

El tope es de USD 5 al mes (P-02). El proveedor no dice el costo en cada respuesta, solo las fichas,
y sus precios cambian y no siempre se publican igual.

## Decisión

- Cada llamada suma a una fila del mes (`gasto_ia`), estimada por lo alto: USD 1,50 por millón de
  fichas en modelos «lite» y 4,50 en los demás. Los vectores se cuentan por letras, a 4 por ficha.
- Avisos a la administración al 50, 80 y 100 %, una vez por mes; `/estado` lo muestra.
- Al 100 %: se sigue recibiendo y guardando; análisis, organización, índice e informes quedan en
  cola hasta el mes siguiente o hasta subir el tope. Las consultas siguen con el modelo ligero.
- Diferencia con C09: no se ofrece «generar igual confirmando el costo». Quien lo quiera ya puede
  pedir «… para mi IA», que no gasta.

## Consecuencias

- El gasto real será menor que el estimado; con claves gratuitas no se cobra nada.
- Las consultas pueden sumar céntimos por encima del tope.
- El mes es el calendario en UTC.
