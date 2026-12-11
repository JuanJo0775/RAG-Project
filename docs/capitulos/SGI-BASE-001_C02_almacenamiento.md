# SGI-BASE-001 · Capítulo 2: Almacenamiento, respaldo y sincronización

| Propiedad | Valor |
|---|---|
| Documento maestro | SGI-BASE-001 |
| Capítulo | 2 — Almacenamiento, respaldo y sincronización |
| Estado | Cerrado (04-dic-2026) |
| Secciones del maestro | 12.3, 12.4, 13, 21.2 |

## 1. Propósito y alcance

Este capítulo decide dónde y cómo se guardan las capas de información definidas en C01, cuánto espacio se necesita en 6 y 12 meses, cómo se respalda, cómo se depura y qué pasa cuando el equipo principal no está disponible.

- **Entradas:** C01 (archivos por huella, RF-01 a RF-10) y las decisiones AC-04, AC-12, AC-13, AC-15 y AC-16.
- **Sin selección tecnológica (AC-07):** los servicios y precios que aparecen son referencias para dimensionar. La elección concreta se hace en C10.
- **Fuera de alcance:** colas e ingesta (C04) y despliegue del servicio (C09), salvo donde condicionan el almacenamiento.

## 2. Qué ocupa espacio

| Capa (12.3) | Qué contiene | Peso relativo | Si se pierde | ¿Se copia? |
| --- | --- | --- | --- | --- |
| Originales | Fotos y documentos (PDF, Word, Excel y similares) | Casi todo el volumen | Irrecuperable | Sí |
| Datos estructurados | Recepciones, elementos, versiones, entidades, relaciones, afirmaciones, aclaraciones | Muy bajo (megabytes) | Se pierde la organización | Sí |
| Eventos | Historial de cambios | Muy bajo | Se pierde la trazabilidad | Sí |
| Extracciones e interpretaciones | Texto de documentos, OCR, transcripciones, descripciones | Bajo | Las transcripciones de audio son originales (AC-12); el resto se regenera con costo de IA | Sí |
| Índices | Estructuras de búsqueda | Bajo a medio | Se reconstruyen (RF-04) | No |
| Resultados y exportaciones | Informes y paquetes generados | Bajo | Regenerables, pero pudieron entregarse | Sí |
| Temporales | Audio en espera de transcripción, archivos en tránsito | Transitorio | Solo antes de conservarse | No |

No hay video ni audio permanente (AC-12, AC-13): se eliminan los dos tipos de archivo que suelen dominar el volumen.

## 3. Estimación de volumen

No hay cifras reales de uso (20.1); se dimensiona con escenarios.

| Escenario | Fotos por semana | Documentos por semana | 6 meses | 12 meses |
| --- | --- | --- | --- | --- |
| Bajo | 20 | 10 | 2,7 GB | 5,4 GB |
| Medio | 60 | 25 | 7,9 GB | 15,9 GB |
| Alto (holgado) | 150 | 60 | 19,7 GB | 39,5 GB |

Supuestos: foto original enviada como archivo, 4 MB; documento, 1,5 MB; derivados, índices y datos, 10 % adicional; los duplicados exactos no suman.

**DA-01:** se dimensiona para 80 GB (escenario alto a 2 años) y la arquitectura debe soportar 800 GB sin rediseño. La depuración periódica (AC-15) reduce el volumen real.

## 4. Requisitos del almacenamiento

| Id | Requisito | Origen |
| --- | --- | --- |
| RA-01 | Durabilidad: ningún original se pierde por la falla de una sola cuenta, disco o proveedor. | 13.4, AC-04 |
| RA-02 | Recepción continua aunque el computador del usuario esté apagado. | 13.8, 3.1.3 |
| RA-03 | Recuperación de originales sin depender de un equipo personal encendido. | 8.3, 13.8 |
| RA-04 | Costo: sin suscripciones obligatorias; costo recurrente proporcional al volumen. | 13.1 |
| RA-05 | Privacidad: lo que se guarda en la nube va cifrado antes de salir, con claves que el proveedor no tiene. | 14.3, 14.6 |
| RA-06 | Portabilidad: los originales se leen y copian con herramientas estándar y se mueven de proveedor sin conversión. | 15.6 |
| RA-07 | Inmutabilidad: un original no se sobrescribe; la única forma de borrar es una depuración confirmada por el usuario (AC-15). | RF-02 |
| RA-08 | Integridad verificable de cada copia contra su huella. | 14.4, RF-01 |
| RA-09 | Restauración con procedimiento ensayado periódicamente. | 13.4, CA-19 |
| RA-10 | Escala: 800 GB sin rediseño. | 15.2 |

**Restricción del canal:** en el canal candidato (Telegram), un bot que usa el servicio público solo descarga archivos de hasta 20 MB; con un servidor propio del API en modo local el límite de descarga desaparece y la subida llega a 2000 MB. Las fotos enviadas como foto, no como archivo, llegan recomprimidas. Se resuelve en C07.

## 5. Escenarios de almacenamiento

| Escenario | Durabilidad | Recepción con PC apagado | Recuperación con PC apagado | Costo | Complejidad |
| --- | --- | --- | --- | --- | --- |
| A. Nube, una sola cuenta | Parcial | Sí | Sí | Bajo | Baja |
| B1. Local en el PC | No | No | No | Nulo | Baja |
| B2. NAS o servidor propio | Parcial | Solo si siempre encendido | Ídem | Alto al inicio | Media |
| C. Varias cuentas unidas con herramienta genérica | No | Sí | Sí | Nulo | Alta y frágil |
| D1. PC principal + buzón en la nube | Sí | Sí | No | Bajo | Media |
| D2. Nube principal + réplica en PC + disco externo | Sí | Sí | Sí | Bajo | Media, con mantenimiento manual |
| **D3-G. Grupo de cuentas gratuitas gestionado por el sistema, con copia cruzada** | **Sí** | **Sí** | **Sí** | **Cero** | **Media, sin mantenimiento manual** |
| D3-O. Almacenamiento de objetos + copia en segundo proveedor | Sí | Sí | Sí | Centavos al mes | Media |

### Escenario elegido: D3-G (AC-16)

- **Una sola ubicación lógica en la nube** que el usuario usa y ve; el PC y el disco no forman parte del diseño. El disco de 1 TB queda disponible para exportaciones manuales y para las descargas de la depuración.
- **Grupo de 3 o 4 cuentas gratuitas dedicadas**, de uno o varios proveedores, no las personales del usuario.
- **La unión la hace el propio sistema**, no una herramienta genérica. Las herramientas genéricas eligen cuenta por espacio libre y algunas no pueden leerlo en Google Drive, lo que provoca fallos al llenarse una cuenta. El sistema conoce el tamaño de cada archivo, lleva su propia cuenta del espacio usado y registra dónde queda cada original (RF-10).
- **Cada original en dos cuentas distintas**, de proveedores distintos cuando sea posible. Con tres cuentas de 15 GB quedan unos 22 GB útiles con copia: el escenario bajo cabe unos 4 años, el medio unos 17 meses y el alto unos 7.
- **Riesgo aceptado:** un proveedor no limita el número de cuentas, pero crearlas solo para evitar límites podría considerarse abuso. Se mitiga con pocas cuentas y mezclando proveedores.
- **Plan de migración:** si se acerca el límite o aparece una señal de bloqueo, se pasa a D3-O. El almacenamiento está detrás de una interfaz propia (12.4), así que el cambio no toca el resto del sistema.

### Referencias a los archivos

Los datos estructurados guardan la descripción de cada imagen y el contenido extraído de cada documento, junto con una referencia interna al archivo (proveedor, cuenta, ubicación y huella). Nunca se guarda un enlace público. Cuando el usuario pide un archivo, el sistema lo entrega por el canal o genera un enlace temporal que vence en minutos (C06, C08).

## 6. Costos de referencia

Precios consultados el 04-dic-2026, antes de impuestos locales.

| Tipo de servicio | Ejemplo de referencia | Modelo de cobro | Gratis | A 40 GB | A 80 GB |
| --- | --- | --- | --- | --- | --- |
| Almacenamiento de objetos económico | Backblaze B2 | USD 6,95 por TB al mes | 10 GB | ≈ USD 0,21/mes | ≈ USD 0,49/mes |
| Almacenamiento de objetos sin cargo de salida | Cloudflare R2 | USD 0,015 por GB al mes | 10 GB | ≈ USD 0,45/mes | ≈ USD 1,05/mes |
| Caja de almacenamiento de capacidad fija | Hetzner Storage Box BX11 | 1 TB por €3,20 al mes sin IVA | No | €3,20/mes | €3,20/mes |
| Nube de consumo | Google One | 100 GB por USD 1,99 al mes | 15 GB por cuenta | USD 1,99/mes | USD 1,99/mes |
| Disco externo | Disco de 1 TB en Colombia | Compra única | — | COP 290.000 a 370.000 | Ídem |

Conclusiones:

- El costo de almacenamiento es marginal frente al costo de IA.
- D3-G tiene costo cero mientras el grupo tenga espacio; los niveles gratuitos de almacenamiento de objetos (10 GB) también pueden formar parte del grupo.
- D3-O, como plan de migración, cuesta menos de USD 2 al mes a dos años en el escenario alto.

## 7. Respaldo, verificación, depuración y restauración

### Copias

| Capa | Ubicación | Copia | Frecuencia | Retención |
| --- | --- | --- | --- | --- |
| Originales y transcripciones de audio | Una cuenta del grupo, cifrados | Otra cuenta del grupo, de otro proveedor cuando sea posible | Al conservar cada archivo | Hasta que el usuario lo depure (AC-15) |
| Datos estructurados y eventos | Donde corre el servicio | Instantánea cifrada en el grupo | Diaria | 30 diarias, 12 mensuales, anuales sin límite |
| Extracciones, interpretaciones y resultados | Junto a los datos estructurados | Incluidos en la instantánea | Diaria | Igual que los datos |
| Índices y temporales | Donde corre el servicio | No se copian | — | Se reconstruyen (RF-04) |

La copia se hace sola; el usuario no la gestiona. No hay tercera copia fuera de línea: es una concesión aceptada para no mantener nada a mano.

### Verificación de integridad

- Al conservar: huella antes y después de guardar; si no coinciden, se reintenta.
- Mensual: muestra aleatoria del 5 % de los originales en cada copia.
- Trimestral: verificación completa de ambas copias.
- Si un archivo no coincide: se restaura desde la otra copia y se registra un evento.

### Depuración periódica (AC-15)

1. El usuario la pide; el sistema nunca la inicia ni borra por su cuenta.
2. El sistema prepara la lista de originales del periodo, agrupados por dimensiones y entidades, con descripción y tamaño, y marca los citados en resultados ya generados.
3. El usuario elige qué conservar en la nube, qué descargar y qué borrar.
4. Descarga opcional: lo elegido se entrega como paquete, con un índice de descripciones, para guardarlo en el PC o en un disco.
5. Confirmación final con número de archivos, GB a liberar y aviso de que no se podrán recuperar.
6. Borrado en ambas copias; es la única operación que borra en las copias y queda registrada como depuración.
7. Registro: evento con fecha, huella y descripción de cada archivo borrado; los resultados que lo citaban lo muestran como depurado.

Por defecto se borran los archivos y se conservan el texto y la organización. Si el usuario quiere empezar desde cero también en eso, puede pedirlo.

### Restauración

| Situación | Procedimiento | Objetivo de tiempo |
| --- | --- | --- |
| Se daña un original en una copia | Se copia desde la otra copia verificada | Minutos, automático |
| Se pierde el equipo donde corre el servicio | Se reinstala y se restaura la última instantánea | Horas |
| Se pierde o bloquea una cuenta del grupo | Se crea o agrega otra y se repuebla desde las copias | Horas a un día |
| Se corrompen los datos estructurados | Se restaura la última instantánea válida y se reaplican los eventos posteriores | Horas |
| Se pierden a la vez las dos cuentas que tienen un mismo archivo | No recuperable, salvo descargas manuales del usuario | Riesgo aceptado |

Cada trimestre se ensaya la restauración completa en un entorno de prueba (CA-19).

## 8. Sincronización y disponibilidad

### Reglas

1. Copias en una sola dirección; nunca se copia de vuelta salvo en una restauración explícita.
2. Fuera de una depuración no hay borrados; un archivo que desaparece sin depuración registrada se trata como daño y se restaura.
3. Idempotente por huella: si el archivo ya existe con esa huella, no se copia de nuevo.
4. Un solo escritor para los datos estructurados; no se sincronizan en dos direcciones.
5. Cola persistente con reintentos para cada transferencia.
6. Un archivo cuenta como copiado solo cuando la copia coincide con su huella.

### Qué funciona en cada situación

| Situación | Recibir | Conservar | Procesar | Recuperar originales | Generar resultados |
| --- | --- | --- | --- | --- | --- |
| Todo disponible | Sí | Sí | Sí | Sí | Sí |
| PC del usuario apagado | Sí | Sí | Sí | Sí | Sí |
| Sin conexión a una cuenta del grupo | Sí | Sí, en otra cuenta | Sí | Sí, desde la copia | Sí |
| Proveedor de IA caído | Sí | Sí | En espera | Sí | No |
| Servicio activo caído | No; el canal retiene mensajes por tiempo limitado, que no es almacenamiento (11.3) | No | No | No | No |

El servicio activo es el único punto de falla; su disponibilidad y costo se diseñan en C09.

### Temporales

El servicio guarda cada archivo en un espacio temporal hasta confirmar sus dos copias por huella. El audio permanece ahí hasta verificar su transcripción (AC-12).

## 9. Arquitectura de almacenamiento

```text
Canal ──envía──> Servicio activo ──conserva por huella──> Grupo de cuentas (ubicación única lógica)
                 (receptor y cola,                          cuenta A ─┐
                  procesamiento,                            cuenta B ─┼─ cada original en dos cuentas,
                  texto, datos, índices,                    cuenta C ─┤  de proveedores distintos
                  referencias a archivos)                   cuenta D ─┘  cuando sea posible
```

El usuario solo interactúa con el canal. Las copias no se consultan en el día a día; existen para restaurar.

## 10. Decisiones del capítulo

| Id | Decisión | Base |
| --- | --- | --- |
| DA-01 | Dimensionar para 80 GB y soportar 800 GB sin rediseño. | Sección 3 |
| DA-02 | Escenario D3-G: una sola ubicación lógica en la nube, formada por un grupo de 3 o 4 cuentas gratuitas dedicadas de uno o varios proveedores; D3-O como plan de migración. | AC-16 |
| DA-03 | Todo lo que se guarda en la nube se cifra antes de subir, con claves que el proveedor no tiene. | RA-05 |
| DA-04 | Originales por huella; texto y organización en los datos estructurados, con referencia interna a cada archivo, nunca enlace público. | RF-01, RF-10 |
| DA-05 | Cada original en dos cuentas distintas; verificación y ensayo de restauración de la sección 7. | AC-04, CA-19 |
| DA-06 | Sincronización en una dirección, idempotente por huella y con un solo escritor. | Sección 8 |
| DA-07 | Índices y temporales no se copian. | RF-04 |
| DA-08 | La unión de cuentas la hace el propio sistema; cuentas dedicadas y pocas. | Sección 5 |
| DA-09 | La única forma de borrar originales es la depuración periódica pedida y confirmada por el usuario, con descarga opcional previa. | AC-15 |

## Fuentes

Consultadas el 04-dic-2026:

- Backblaze B2, precios: https://www.backblaze.com/pricing.md
- Cloudflare R2, precios: https://developers.cloudflare.com/r2/pricing/index.md
- Hetzner Storage Box BX11: https://www.hetzner.com/storage/storage-box/bx11/?country=dk
- Google One, planes: https://one.google.com/about/plans
- Discos externos de 1 TB en Colombia: https://listado.mercadolibre.com.co/disco-externo-1tb
- Servidor local del API de bots de Telegram: https://raw.githubusercontent.com/tdlib/telegram-bot-api/master/README.md
- Foro de rclone, uniones que fallan al llenarse una cuenta: https://forum.rclone.org/t/union-storage-how-to-fill-upstream-sequentially/25193
- Guía sobre múltiples cuentas de Google: https://ray-oh.github.io/HomeMediaStream/r-clone.html
- FileRev, almacenamiento gratuito en Google Drive: https://filerev.com/blog/ways-storage-google-free/

> **Nota (08-dic-2026, ADR-021):** además de las dos copias en la nube hay un respaldo **opcional** y manual en un disco físico. Ver [respaldo](../respaldo.md).

> **Nota (11-dic-2026, ADR-022):** en el MVP cada original se guarda **una sola vez**; la doble copia queda como ajuste.
