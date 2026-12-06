# SGI-BASE-001 · Capítulo 11: Pruebas y aceptación

Estado: cerrado (06-dic-2026). Define cómo se comprueba que el sistema cumple C01 a C10 y cuándo el piloto se da por aceptado (AC-18: completamente funcional).

## 1. Principios

- Cada requisito verificable de C01 a C10 tiene al menos una prueba que lo nombra; una tabla de trazabilidad lo muestra.
- Las pruebas corren solas en cada cambio (integración continua, C10 sección 8).
- La IA externa se prueba con dobles (respuestas grabadas) para que las pruebas sean repetibles y gratis, y con un lote pequeño real antes de cada entrega.
- Se prueba en las condiciones más pobres: 512 MB de memoria y sin disco propio (Render + Neon).

## 2. Niveles de prueba

| Nivel | Qué cubre | Ejemplos |
| --- | --- | --- |
| Unitarias | Reglas puras del dominio | Huella SHA-256 y duplicados (C01); contradicción solo con solapamiento (AC-10); orden de autoridad (AC-11); fusión RRF (C03) |
| Integración | Núcleo con PostgreSQL, grupo de cuentas e IA simulada | Ingesta E1–E9 con reinicio a mitad e idempotencia (C04); doble copia (C02); purga (AC-15) |
| Extremo a extremo | Bot de Telegram de prueba y espacio de prueba | Foto → "recibido" → "organizado"; respuesta con citas; Word, PDF, Excel y ZIP (C06) |
| Seguridad | Fronteras de C08 | Aislamiento de espacios; instrucciones escondidas no se ejecutan; enlaces vencen a los 30 minutos; contenido sensible nunca a nivel gratuito; acceso MCP solo lectura |
| Recuperación | C09 | Restaurar en máquina nueva en 4 horas o menos; caída de menos de 24 horas sin perder mensajes |
| Rendimiento | Límites reales | Núcleo bajo 512 MB con carga; base bajo 1 GB con el volumen proyectado |
| Calidad de recuperación | C03 | Preguntas con respuestas conocidas sobre el corpus |

## 3. Corpus de prueba

Un espacio ficticio sin datos reales: fotos de actividades y talleres (sin rostros), PDF digitales y escaneados, Word y Excel, notas de voz y de texto, con contradicciones y versiones sembradas. Incluye 30 a 50 preguntas con respuesta y fuentes esperadas. Se versiona junto al código.

## 4. Calidad medida con SonarQube y alineada con ISO (AC-17)

Marco: ISO/IEC 25010 (características), ISO/IEC 25023 (medidas) e ISO/IEC 25040 (evaluación). SonarQube mide lo que depende del código; lo demás se mide con las pruebas de la sección 2.

### 4.1 Lo que mide SonarQube

| Característica ISO/IEC 25010 | Subcaracterísticas | Medida en SonarQube | Meta |
| --- | --- | --- | --- |
| Fiabilidad | Madurez, tolerancia a fallos | Errores y calificación de fiabilidad | 0 bloqueantes o críticos; A |
| Seguridad | Confidencialidad, integridad, autenticidad | Vulnerabilidades, puntos sensibles, calificación de seguridad | 0 vulnerabilidades; 100 % revisados; A |
| Mantenibilidad | Modularidad, analizabilidad, modificabilidad | Deuda técnica, complejidad cognitiva, duplicación | A (deuda ≤ 5 %); complejidad ≤ 15 por función; duplicación ≤ 3 % |
| Mantenibilidad | Capacidad de ser probado | Cobertura | ≥ 80 % en el núcleo y en código nuevo |

Estas metas forman la compuerta de calidad: si no se cumplen, el cambio no se integra.

### 4.2 Lo que se mide fuera de SonarQube

| Característica ISO/IEC 25010 | Cómo se mide | Fuente |
| --- | --- | --- |
| Idoneidad funcional | Escenarios extremo a extremo y calidad de recuperación | Sección 5; C03 |
| Eficiencia de desempeño | Memoria, tiempos, tamaño de la base | C04, C09, C10 |
| Compatibilidad | La misma imagen en Oracle, Render + Neon y el PC | C10 |
| Capacidad de interacción | Preguntas y avisos por semana; uso sin interrupciones innecesarias | AC-19, C07 |
| Fiabilidad (disponibilidad, recuperabilidad) | Disponibilidad mensual y ensayo de recuperación | C09 |
| Seguridad (no repudio, rendición de cuentas) | Pruebas de C08 y registro de eventos inmutable | C01, C08 |
| Flexibilidad (portabilidad) | Reinstalar desde cero con la guía de despliegue | C09 |
| Protección | No perder originales ni ejecutar instrucciones del contenido | C02, C08 |

### 4.3 Cómo se corre

- SonarQube Community Build en contenedor o SonarQube Cloud gratuito si el repositorio es público; se decide al iniciar la implementación.
- Análisis en cada cambio dentro de la integración continua, con reporte de cobertura.
- Informe mensual de calidad con ambas tablas para la evaluación del piloto (ISO/IEC 25040).

## 5. Aceptación del piloto

El piloto dura 4 semanas de uso real y se acepta cuando se cumple todo esto:

1. Todas las métricas obligatorias de C01 a C09 en verde en /estado.
2. Los escenarios extremo a extremo pasan en el alojamiento elegido.
3. Ningún original perdido; toda respuesta cita sus fuentes.
4. El gasto de IA no supera el tope (USD 5 provisional).
5. Un ensayo de recuperación completo exitoso.
6. El usuario confirma uso diario sin interrupciones innecesarias (AC-19).

Duración confirmada por el usuario el 06-dic-2026. Los problemas se corrigen sobre la marcha, sin detener el piloto; si uno afecta un criterio, ese criterio se vuelve a medir tras la corrección.

## 6. Decisiones y pendientes

| Id | Decisión |
| --- | --- |
| PA-01 | Trazabilidad requisito → prueba obligatoria |
| PA-02 | IA con dobles en integración continua y lote real antes de cada entrega |
| PA-03 | Pruebas en el perfil más pobre (512 MB, sin disco) |
| PA-04 | Corpus ficticio versionado con preguntas de referencia |
| PA-05 | Metas SonarQube alineadas con ISO/IEC 25010 como compuerta de integración |
| PA-06 | Piloto de 4 semanas con seis criterios de aceptación y correcciones sobre la marcha |

### Pendientes (para la implementación)

- [ ] Construir el corpus de prueba.
- [ ] Fijar la meta numérica de calidad de recuperación con la primera medición (C03).
