# SGI-BASE-001 · Capítulo 9: Operación

Estado: cerrado (06-dic-2026) con P-01 abierto (registro en Oracle). Capítulo detallado del documento maestro SGI-BASE-001. Desarrolla las secciones 13.8, 15 y 20.6 del maestro y la alternativa 18.12.

## 1. Qué corre en el servicio activo

Una sola máquina siempre encendida. Ningún componente guarda originales: van al grupo de cuentas (AC-16).

| Componente | Función | Consumo aproximado |
| --- | --- | --- |
| Servidor propio del canal (C07) | Recibir y enviar por Telegram | Bajo |
| Núcleo | Colas, tareas, clasificación, recuperación, generación | Bajo a medio; la IA corre fuera |
| Base de datos | Datos estructurados y eventos | Bajo |
| Índices de búsqueda | Textual y semántica (C03) | Medio en memoria |
| Procesadores locales | Extracción de texto, OCR convencional, armado de Word, PDF, Excel y ZIP | Medio, por momentos |
| Temporales | Archivos en tránsito hasta tener dos copias | Variable |

El mínimo de 18.12 (2 núcleos, 4 GB, 64 GB) alcanza para el piloto si describir imágenes, transcribir y redactar se hace con IA externa (AC-20).

## 2. Opciones de alojamiento comparadas (consulta del 04-dic-2026)

| Opción | Recursos | Siempre encendida | Tarjeta | Riesgo de cobro | Mantenimiento | Viable |
| --- | --- | --- | --- | --- | --- | --- |
| Oracle Cloud Always Free | Arm; cupo reducido a 2 OCPU y 12 GB en junio de 2026 | Sí | Sí, para verificar identidad | Bajo: no se cobra salvo actualizar a pago | Medio | **Sí** |
| PC del usuario | Ver P-03 | Solo si nunca se apaga | No | Nulo; luz e internet del hogar | Alto | Sí, alternativa |
| Google Cloud e2-micro | Máquina pequeña, 30 GB | Sí | Sí | Medio | Medio | No: memoria insuficiente |
| Render gratuito solo | Servicio web pequeño | No: se apaga a los 15 min y borra su disco | No | Nulo | Bajo | No |
| Koyeb gratuito | 512 MB, 0,1 CPU | No | Sí, retención de USD 29 | Medio | Bajo | No |
| Servidor virtual de pago | 2 a 4 GB | Sí | Sí | Costo fijo de pocos dólares | Medio | Plan de último recurso |

### Variante del usuario: nube gratuita distribuida, sin tarjeta

Render solo procesa; la base vive en otro servicio gratuito; los originales en el grupo de cuentas.

| Pieza | Servicio | Nivel gratuito | Condición |
| --- | --- | --- | --- |
| Procesamiento | Render | 512 MB, 0,1 CPU, 750 h/mes; se apaga tras 15 min sin tráfico; disco efímero | Recepción por webhook y aviso externo periódico; nada en su disco |
| Base de datos e índices | Neon | 1 GB por proyecto, 100 h de cómputo al mes, se apaga a los 5 min y despierta en milisegundos; sin tarjeta | Consultar solo cuando hay trabajo; si se agota un cupo, se suspende hasta el mes siguiente |
| Base (alternativa) | Supabase | 500 MB; pausa tras 7 días de poca actividad, reactivación manual, sin copias | Menos adecuada |
| Originales | Grupo de cuentas (C02) | Según cada cuenta | Sin cambios |

Lo que se pierde frente a Oracle o el PC: no cabe el servidor propio del canal (vuelve el límite de 20 MB); poca potencia para OCR y PDF grandes; dependencia de tres servicios gratuitos; 1 GB de base hay que vigilarlo; Render puede suspender servicios con tráfico inusual.

### Riesgos de Oracle

- Acepta tarjetas de débito que funcionan como de crédito; rechaza débito con PIN, virtuales de un solo uso y prepago. Una débito con pagos por internet debería pasar usando la tarjeta física; solo el registro lo confirma.
- No actualizar nunca la cuenta a pago.
- Una cuenta por persona.
- El cupo gratuito ya se redujo en 2026; el diseño cabe en menos.
- A veces no hay capacidad Arm en la región; se reintenta.
- Las máquinas gratuitas solo se crean en la región elegida al registrarse.
- Cuentas inactivas 30 días o más pueden suspenderse; el uso diario lo evita.

## 3. Recomendación

**Cambio (06-dic-2026, AC-22 y ADR-018):** se empieza por la opción 2, la nube distribuida, y se pasa a Oracle si hace falta. La tabla conserva la comparación original.

| Orden | Opción | Requisito | Lo mejor | Lo peor |
| --- | --- | --- | --- | --- |
| 1 | Oracle Cloud Always Free | Que acepte la tarjeta débito | Siempre encendida, recursos de sobra, servidor propio del canal | Tarjeta; el cupo puede cambiar |
| 2 | Nube distribuida (Render + Neon + grupo de cuentas) | Ninguno | Sin tarjeta, sin equipo en casa | Pocos recursos, límite de 20 MB, tres dependencias |
| 3 | PC del usuario | Equipo siempre encendido | Sin tarjeta, más recursos, servidor propio del canal | Luz, internet y mantenimiento en casa |

Último recurso: servidor virtual de pago. Como los originales viven en el grupo de cuentas y todo se instala en contenedores con configuración separada, cambiar de opción es restaurar.

## 4. Disponibilidad, monitoreo y recuperación

Telegram guarda mensajes pendientes como máximo 24 horas (C07).

| Objetivo | Meta |
| --- | --- |
| Detectar una caída | ≤ 15 minutos |
| Recuperar el servicio | ≤ 4 horas; nunca más de 24 |
| Pérdida de originales confirmados como "recibido" | Ninguna |
| Pérdida de datos estructurados | ≤ 1 hora |

- Reinicio automático de cada componente y arranque solo al encender la máquina.
- Latido hacia afuera cada 5 minutos a un servicio externo gratuito que avisa por Telegram o correo.
- Revisión interna cada 5 minutos de canal, grupo de cuentas y proveedores de IA.
- Eventos copiados cifrados cada hora, además de la instantánea diaria (C02).

Procedimiento si la máquina se pierde: crear máquina nueva, instalar con la guía y la configuración, restaurar instantánea y eventos, reconstruir índices (RF-04), reconectar el canal. Se ensaya con la restauración trimestral de C02.

## 5. Despliegue y actualizaciones

- Contenedores y configuración separada del código; secretos de C08 fuera del código.
- Guía de despliegue paso a paso, escrita en la implementación.
- Actualizaciones con instantánea previa, prueba rápida y vuelta atrás si falla.
- Parches de seguridad del sistema operativo automáticos; los del canal y dependencias, mensuales.
- Mantenimiento mensual de 30 minutos, resumido con /estado (C07).

## 6. Costos y tope de IA

| Concepto | Costo previsto |
| --- | --- |
| Almacenamiento de originales | USD 0 |
| Máquina del servicio activo | USD 0 (Oracle, Render + Neon) o luz (PC) |
| Vigilancia externa | USD 0 |
| IA | Variable; se mide el primer mes |

Tope mensual de IA: USD 5 provisional (04-dic-2026). Alertas al 50, 80 y 100 %. Al 100 %: se sigue recibiendo y conservando todo; el procesamiento de fondo queda en cola; consultas con los modelos más baratos; generación pide confirmación con costo estimado. Cada proveedor con su propio límite de gasto cuando lo ofrezca.

## 7. Métricas, decisiones y pendientes

| Métrica obligatoria | Meta |
| --- | --- |
| Disponibilidad mensual | ≥ 99 % |
| Detección de caída | ≤ 15 min |
| Recuperación | ≤ 4 h |
| Mensajes perdidos por caídas < 24 h | 0 |
| Pérdida de datos estructurados | ≤ 1 h |
| Gasto de IA sobre el tope | 0 |
| Cobros inesperados | 0 |
| Ensayo trimestral de recuperación | Exitoso |

| Id | Decisión |
| --- | --- |
| DO-01 | Una sola máquina siempre encendida con canal, núcleo, base, índices, procesadores y temporales (en la nube distribuida, repartidos entre Render y Neon) |
| DO-02 | Orden: Oracle Always Free sin actualizar a pago; nube distribuida Render + Neon; PC; servidor de pago como último recurso |
| DO-03 | Reinicio automático, latido externo cada 5 minutos y revisión interna |
| DO-04 | Eventos cada hora y procedimiento de recuperación ensayado |
| DO-05 | Contenedores y configuración separada |
| DO-06 | Actualizaciones con instantánea, prueba rápida y vuelta atrás |
| DO-07 | Tope mensual de IA con alertas y degradación sin pérdida |

### Pendientes

- [ ] **P-01 Registro en Oracle** con la tarjeta débito física. Si la rechaza, se elige entre la nube distribuida y el PC.
- [x] **P-02 Tope de IA:** USD 5 al mes provisional, ajustable tras el primer mes.
- [x] **P-03 Datos del PC** (06-dic-2026, aún no es la opción definitiva): Toshiba portátil, Intel Core i3-2350M (2 núcleos, 4 hilos, 2,3 GHz), 8 GB, SSD de unos 500 GB, hoy con Windows 10. Cumple. Sin batería funcional: cada corte lo apaga, así que se configura para encender al volver la corriente si la placa lo permite y todo arranca solo; UPS opcional. Habría que formatear con Linux para servidor sin entorno gráfico. Consumo de 15 a 25 W. Transcripción local lenta: el audio sigue en Gemini.

### Asignación de modelos (para C10)

- Organizar y leer fotos y documentos: Gemini gratuito como principal; al agotar el cupo, alternar con otros proveedores, incluidos chinos (DeepSeek, Qwen), que solo reciben contenido no marcado como sensible.
- Informes: el modelo que elija el usuario, posiblemente Claude.
- El sistema es genérico; las fotos son de actividades, no retratos. DS-10 se aplica a lo que el usuario marque como sensible.
- No se suman cupos gratuitos con varias cuentas o proyectos del mismo proveedor; sí se alterna entre proveedores distintos.
