# ADR-021 · Respaldo opcional en un disco físico

- **Estado:** Aceptado
- **Fecha:** 2026-12-08
- **Fuente:** SGI-SDD-001

- **Contexto:** el riesgo mayor es perder una cuenta entera o la base; las dos copias en la nube no cubren un error propio ni la pérdida de varias cuentas.
- **Decisión:** un comando manual baja los originales cifrados y exporta la base, cifrada con la clave maestra, a un disco. Restaura sobre una base vacía sin necesitar las nubes. Es opcional: nada depende de él.
- **Descartadas:** copia automática (el disco no está siempre conectado); `pg_dump` (otra herramienta, con versión atada al servidor).
- **Consecuencias:** quien lo usa guarda la clave maestra aparte; una tabla nueva se agrega a la lista del respaldo (una prueba lo exige). Lee entre espacios por `sistema.py` (ADR-020), solo al ejecutarlo la persona dueña.
- **Origen:** C02, pedido del 08-dic-2026.
