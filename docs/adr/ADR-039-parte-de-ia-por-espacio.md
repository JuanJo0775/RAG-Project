# ADR-039 · Cada espacio puede tener una parte del tope de IA

- **Estado:** Aceptado
- **Fecha:** 2026-12-13
- **Fuente:** RQF-59; precisa ADR-023 y ADR-037

- **Contexto:** el tope de IA es de todo el sistema y un espacio puede agotarlo.
- **Decisión:** sin límite por defecto. La administración le pone a un espacio 10, 25 o 50 % desde Control. El gasto del espacio sale de `uso_ia` y las colas de análisis, organización, índice e informes saltan los espacios que ya lo alcanzaron, sin gastarles intentos. Recibir y buscar siguen igual.
- **Descartadas:** reparto automático en partes iguales (deja IA sin usar); frenar en la llamada a la IA (gastaría los reintentos hasta abandonar el trabajo).
- **Consecuencias:** el tope se copia a la base al arrancar. Los vectores del índice no se anotan por espacio, así que no cuentan en su parte (sí en el tope global). Lo pendiente de un espacio frenado se retoma con la siguiente actividad del mes nuevo o al subirle la parte.
