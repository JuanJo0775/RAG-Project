# SGI-PLAN-001 · Plan de implementación por iteraciones

Estado: aprobado (06-dic-2026). Deriva de SGI-SDD-001, SGI-ADR y SGI-SRS-001.

## 1. Principios

- Primero lo que no se puede perder: recibir y conservar antes que entender o buscar.
- Cada iteración deja algo usable por Telegram y pasa la compuerta de SonarQube y sus pruebas.
- Se desarrolla en el perfil más pobre (512 MB, sin disco propio).
- La duración depende de la dedicación; se mide cada iteración y se ajusta la siguiente.
- Una iteración termina solo si sus requisitos P1 tienen prueba en verde.

## 2. Iteraciones

| It. | Nombre | Qué se construye | Requisitos | Criterio de salida |
| --- | --- | --- | --- | --- |
| I0 | Cimientos | Repositorio, módulos (puertos y adaptadores), integración continua, SonarQube, Docker multiarquitectura (construida y probada en GitHub Actions), configuración y secretos, esquema con migraciones y seguridad por filas, reloj y registro estructurado | RNF-28, RNF-36 a RNF-41 | Compuerta en verde con un caso por nivel; imagen corre en GitHub Actions con 512 MB y en Render |
| I1 | Recibir y conservar | Telegram por webhook, usuarios e invitaciones, espacios, E1–E2 (E3 y E4 pasan a I2), almacén con cifrado de sobre y doble copia, "recibido" | RQF-01 a RQF-04, RQF-14 (recibido), RQF-15, RQF-38 a RQF-40, RQF-49, RNF-11, RNF-22, RNF-27, RNF-29 | Foto, PDF y audio cifrados en dos cuentas; reenvíos sin duplicar; desconocidos ignorados; dos espacios sin fuga |
| I2 | Extraer e interpretar | Colas y reintentos, E3–E6, OCR local, transcripción verificada, enrutador de IA, costo y tope | RQF-07 a RQF-13, RNF-30, RNF-31, RNF-43, RNF-44 | Corpus procesado; tareas sobreviven reinicios; nada sensible a nivel gratuito |
| I3 | Organizar | E7, versiones, contradicciones, preguntas y avisos, aclaraciones, contextos, "organizado" | RQF-05, RQF-06, RQF-14, RQF-16 a RQF-23, RQF-41, RQF-42, RNF-05 a RNF-07, RNF-18 | Primera medición de metas de C05 |
| I4 | Buscar y entregar | E8, índices, consulta estructurada, búsqueda híbrida, vigencia, entregas, enlaces firmados, túnel HTTPS | RQF-24 a RQF-30, RQF-48, RNF-01 a RNF-04, RNF-33 | Metas de C03; reconstrucción de índices |
| I5 | Generar y conectar Claude | Word, PDF, Excel, ZIP, skills, verificación, paquetes, servidor MCP | RQF-31 a RQF-37, RNF-08 a RNF-10 | Informe con citas por ambos caminos; MCP sin escritura ni fuga |
| I6 | Operar | Copias, integridad, depuración, /estado, /pendientes, latido, alertas, JSON Lines, guía de despliegue | RQF-44 a RQF-47, RNF-16, RNF-20 a RNF-26, RNF-34, RNF-42 | Recuperación y descifrado en máquina nueva ≤ 4 h |
| I7 | Piloto | Despliegue y 4 semanas de uso real | Todos los P1 | Seis criterios de C11 en verde |

Espacios y políticas (SGI-AMP-001, ADR-023): en I1, espacio activo (RQF-53), tipos, tamaño, cuota con reservas (RQF-54 a RQF-57) y copias por espacio (RQF-61); en I6, privados a pedido, compartidos, invitaciones por espacio, /politica y /espacios (RQF-50 a RQF-52, RQF-58 a RQF-60). RQF-50 deja de ser posterior al piloto.

## 3. Orden

I0 → I1 → I2 → I3 → I4 → I5 → I6 → I7. Los formatos de I5 pueden avanzar en paralelo con I4; las copias de I6 pueden adelantarse desde I1.

## 4. Preparativos del usuario

| Antes de | Preparativo |
| --- | --- |
| I0 | Hecho (06-dic-2026): repositorio público con SonarQube Cloud |
| I1 | Bot con BotFather (la clave de my.telegram.org solo hará falta con servidor propio del canal) |
| I1 | Cuentas dedicadas MEGA, Google Drive, Box (OneDrive opcional) |
| I1 | Clave maestra con copia en gestor de contraseñas y papel |
| I1 | Hecho (06-dic-2026): Render y Neon, ver [despliegue](despliegue.md) (AC-22); Oracle más adelante si hace falta |
| I2 | Clave de Gemini; cuenta de DeepSeek o Qwen con límite de gasto |
| I2 | Propósito del primer espacio |
| I3 | Material ficticio para el corpus |
| I5 | Skill adaptada de informes |
| I6 | Túnel o proxy HTTPS y servicio de aviso de vida |

Ninguna clave se comparte por chat.

## 5. Riesgos

| Riesgo | Mitigación |
| --- | --- |
| Oracle rechaza la tarjeta | Render + Neon o el PC |
| Recorte de cupos gratuitos | Interfaces propias, alternancia, D3-O |
| Núcleo sobre 512 MB | Medir desde I0; separar procesos o mover a Oracle o PC |
| Calidad bajo la meta | Medir con el corpus desde I3 y ajustar |
| Neon sobre 1 GB o 100 h | Vectores compactos; mover la base |
| MEGA limita transferencias | Colocación por espacio libre; OneDrive como cuarta |

## 6. Pendientes en el camino

- [ ] Registro en Oracle (P-01).
- [ ] Probar rclone (I1).
- [ ] Proveedor de pago para sensibles (I2).
- [ ] Modelo de vectores (I4).
- [ ] Túnel o proxy HTTPS y aviso de vida (I4, I6).
- [x] Dónde corre SonarQube (I0): SonarQube Cloud, ver [calidad](calidad.md).
- [ ] Corpus (I2–I3).
