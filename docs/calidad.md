# Niveles de calidad y flujo de ramas

Aplica ADR-016, AC-17 y C11. Ningún cambio entra a `dev` ni a `main` sin cumplirlos.

## Ramas

| Rama | Papel | Cómo se llega |
| --- | --- | --- |
| `main` | Producción | PR desde `dev` únicamente, con merge commit |
| `dev` | Integración; rama por defecto | PR desde una rama de trabajo, con squash |
| `tipo/descripcion` | Trabajo (`feat/`, `fix/`, `docs/`, `ci/`, `chore/`) | Nace de `dev` |

Las dos ramas fijas están protegidas: solo por PR, con las comprobaciones `calidad` e `imagen` en verde, sin
reescritura de historia ni borrado.

## Niveles

| Nivel | Cuándo | Qué se exige |
| --- | --- | --- |
| 1. Local | Antes de subir | Formato, análisis, tipos y pruebas; el hook de secretos en cada commit |
| 2. PR hacia `dev` | Antes de fusionar | Lo anterior en CI más la compuerta de SonarQube Cloud |
| 3. PR de `dev` a `main` | Antes de publicar | CI en verde; el código ya pasó el nivel 2 |

## Metas

| Meta | Requisito | Quién la exige |
| --- | --- | --- |
| Calificación A en fiabilidad, seguridad y mantenibilidad (código nuevo) | RNF-36 | Sonar way |
| Deuda técnica ≤ 5 % | RNF-37 | Sonar way (calificación A de mantenibilidad) |
| Sin vulnerabilidades nuevas en el código propio | RNF-35 | Sonar way (calificación A de seguridad) |
| Puntos sensibles de seguridad revisados al 100 % | C11 | Sonar way |
| Cobertura ≥ 80 % | RNF-40 | Sonar way (código nuevo) y CI (todo); en local solo se informa |
| Núcleo en 512 MB | RNF-12 | Comprobación `imagen`: arranque real con ese límite |
| Duplicación ≤ 3 % | RNF-39 | Sonar way (código nuevo) |
| Complejidad por función ≤ 15 | RNF-38 | `ruff` bloquea la ciclomática; la cognitiva solo se señala (ver límites) |
| Dependencias hacia adentro | RNF-41 | `tests/unit/test_arquitectura.py` |

## Límites conocidos

- El plan gratuito de SonarQube Cloud no admite compuertas propias (se usa "Sonar way") y solo
  analiza su rama principal, que es `dev`, y los PR hacia ella.
- La complejidad cognitiva > 15 aparece en Sonar como problema, pero no baja la calificación A, así
  que no bloquea sola.
- Sonar no evalúa cobertura ni duplicación en cambios muy pequeños; la cobertura total la exige
  `pytest`.
- Las métricas de recuperación, organización y generación (C03, C05, C06) se medirán con el corpus.
- Las vulnerabilidades de dependencias (RNF-35) las vigila Dependabot: abre alertas y PR hacia
  `dev`; no bloquea por sí mismo los demás PR.
