# Encontrar, parte 3A: entender la frase — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, con TDD.

**Meta:** «lo del taller de lectura con 9B en julio» encuentra eso, o dice qué aflojó.

**Spec:** RQF-24, RQF-29; C03 §4 y §5 (DR-01, DR-02).

## Decisiones

- La IA solo se usa cuando quedan palabras que la lectura sin IA no convierte en filtro, y nunca
  en un espacio sensible. Recibe la frase, la fecha de hoy y los nombres que existen.
- Un nombre que no existe no filtra: pasa a ser texto de búsqueda.
- Filtro exacto (tipo, temas, fechas); el texto ordena dentro de lo filtrado.
- Sin resultados se afloja primero la fecha y luego los temas, y se dice.
- Si la IA falla o no responde nada útil, se busca como antes.

## Siguiente

3B entrega (ZIP, más de 30, resumen); 3C respuestas con fuente; 3D navegar por tema. La búsqueda
por significado espera a `pgvector`.
