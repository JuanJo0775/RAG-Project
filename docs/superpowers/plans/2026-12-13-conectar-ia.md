# Entrega 5: conectar cualquier chat de IA (RQF-37)

**Spec:** C03 §4 a §8, C08, C10 §7, ADR-012.
**Objetivo:** que Claude, ChatGPT, Gemini, Mistral, Perplexity o cualquier cliente MCP lean un
espacio, citen de dónde sale cada dato y no puedan escribir nada.

## Decisiones

- MCP por HTTP sin estado (`POST /mcp`, respuesta JSON). Sin SDK: son seis métodos.
- Dos puertas, porque cada chat admite una distinta: clave en `Authorization: Bearer` y OAuth 2.1
  con PKCE y registro dinámico. En OAuth la persona pega su clave en nuestra página.
- Una clave por persona y espacio, creada y quitada desde el bot. Quitarla corta todo.
- Se guardan solo huellas. Los códigos y los tokens de renovación sirven una vez.
- Nada sensible: ni espacios marcados ni elementos guardados como sensibles (DS-10).
- Las lecturas van en transacciones de solo lectura; cada llamada queda registrada sin contenido.
- Originales: enlace firmado que vence a los 30 minutos (RNF-33).
- Herramientas: `buscar`, `leer_elemento`, `listar_entidades`, `historial`, `enlace_original`, y
  `search` y `fetch` con la forma que pide ChatGPT para investigar.
- La unidad que se entrega es el fragmento con su lugar (página, hoja, diapositiva, minuto),
  calculado al leer desde el texto ya extraído (DR-04, DR-06).

## Tareas

1. `dominio/fragmentos.py`: partir con lugar y elegir los que responden.
2. Migración 0017 `acceso_ia` y repositorio.
3. `aplicacion/acceso_externo.py`: claves, OAuth y enlaces firmados.
4. `aplicacion/lectura_externa.py`: las herramientas.
5. `adaptadores/mcp.py` y `adaptadores/oauth.py`, y sus rutas.
6. Pantalla «Conectar una IA» en el bot, ayuda, ADR-035.

## Fallos a cubrir con prueba

- Clave quitada, caducada o de alguien que salió del espacio: 401.
- Código o token de renovación usado dos veces: rechazado.
- `redirect_uri` distinto del registrado o sin `https`: rechazado sin redirigir.
- Identificador de otro espacio o de algo sensible: «no encontrado».
- Texto guardado con instrucciones: llega marcado como datos.
