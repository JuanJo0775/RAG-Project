# Registro de decisiones de arquitectura (ADR)

Un archivo por decisión. Formato: estado, fecha, fuente, contexto, decisión, alternativas descartadas, consecuencias y origen. Un ADR aceptado no se edita: si cambia, se escribe otro que lo reemplaza y se anota en el estado del anterior. Esta carpeta es el único registro de ADR: una decisión nueva es un archivo nuevo con el siguiente número libre y una fila en esta tabla.

| ADR | Decisión | Estado |
| --- | --- | --- |
| [ADR-001](ADR-001-archivo-elemento-y-version-separados-originales-por-huella.md) | Archivo, elemento y versión separados; originales por huella | Aceptado |
| [ADR-002](ADR-002-evolucion-por-versiones-y-eventos-inmutables.md) | Evolución por versiones y eventos inmutables | Aceptado |
| [ADR-003](ADR-003-clasificacion-emergente-con-dimensiones-y-entidades.md) | Clasificación emergente con dimensiones y entidades | Aceptado |
| [ADR-004](ADR-004-una-sola-base-postgresql-para-datos-busqueda-y-colas.md) | Una sola base PostgreSQL para datos, búsqueda y colas | Aceptado |
| [ADR-005](ADR-005-busqueda-hibrida-fusionada-por-posicion.md) | Búsqueda híbrida fusionada por posición | Aceptado |
| [ADR-006](ADR-006-originales-en-un-grupo-de-cuentas-gratuitas-con-doble-copia.md) | Originales en un grupo de cuentas gratuitas con doble copia | Aceptado; la doble copia obligatoria queda reemplazada por ADR-022 y ADR-023 |
| [ADR-007](ADR-007-cifrado-de-sobre-del-lado-del-cliente.md) | Cifrado de sobre del lado del cliente | Aceptado |
| [ADR-008](ADR-008-tres-opciones-de-alojamiento-con-una-sola-imagen.md) | Tres opciones de alojamiento con una sola imagen | Aceptado; el orden de alojamiento queda reemplazado por ADR-018 |
| [ADR-009](ADR-009-python-asincrono-en-un-solo-proceso-con-puertos-y-adaptadore.md) | Python asíncrono en un solo proceso con puertos y adaptadores | Aceptado |
| [ADR-010](ADR-010-telegram-tras-un-adaptador-con-servidor-propio-de-bot-api.md) | Telegram tras un adaptador, con servidor propio de Bot API | Aceptado |
| [ADR-011](ADR-011-enrutador-de-ia-multiproveedor-con-nivel-gratuito-primero.md) | Enrutador de IA multiproveedor con nivel gratuito primero | Aceptado |
| [ADR-012](ADR-012-informes-por-dos-caminos-con-servidor-mcp-de-solo-lectura.md) | Informes por dos caminos con servidor MCP de solo lectura | Aceptado |
| [ADR-013](ADR-013-generacion-de-documentos-sin-suite-ofimatica.md) | Generación de documentos sin suite ofimática | Aceptado |
| [ADR-014](ADR-014-el-espacio-como-frontera-de-seguridad-con-doble-barrera.md) | El espacio como frontera de seguridad con doble barrera | Aceptado |
| [ADR-015](ADR-015-la-ia-no-ejecuta-acciones.md) | La IA no ejecuta acciones | Aceptado |
| [ADR-016](ADR-016-calidad-con-sonarqube-alineado-a-iso-iec-25010.md) | Calidad con SonarQube alineado a ISO/IEC 25010 | Aceptado |
| [ADR-017](ADR-017-sql-a-mano-con-psycopg-y-aislamiento-por-rol-sin-privilegios.md) | SQL a mano con psycopg y aislamiento por rol sin privilegios | Aceptado |
| [ADR-018](ADR-018-primero-render-neon-oracle-si-hace-falta.md) | Primero Render + Neon, Oracle si hace falta | Aceptado |
| [ADR-019](ADR-019-archivos-repetidos-se-reconocen-solo-dentro-de-un-espacio.md) | Archivos repetidos: se reconocen solo dentro de un espacio | Aceptado |
| [ADR-020](ADR-020-un-unico-modulo-de-sistema-consulta-entre-espacios.md) | Un único módulo de sistema consulta entre espacios | Aceptado |
| [ADR-021](ADR-021-respaldo-opcional-en-un-disco-fisico.md) | Respaldo opcional en un disco físico | Aceptado |
| [ADR-022](ADR-022-una-sola-copia-por-defecto-en-el-mvp.md) | Una sola copia por defecto en el MVP | Aceptado |
| [ADR-023](ADR-023-espacios-privados-y-compartidos-con-politica-por-espacio.md) | Espacios privados y compartidos con política por espacio | Aceptado; reemplazado en parte por ADR-024 |
| [ADR-024](ADR-024-asignacion-de-nube-por-usuario-y-espacios-de-trabajo.md) | Asignación de nube por usuario y espacios de trabajo | Aceptado |
| [ADR-025](ADR-025-autenticacion-en-dos-pasos-obligatoria-para-la-administracion.md) | Autenticación en dos pasos: obligatoria para la administración, opcional para usuarios | Aceptado |
| [ADR-026](ADR-026-papelera-y-depuracion-de-espacios.md) | Papelera de 7 días y depuración de espacios | Aceptado |
| [ADR-027](ADR-027-experiencia-del-chat.md) | Experiencia del chat: formato, teclado numérico, limpieza y reparto | Aceptado |
| [ADR-028](ADR-028-minimo-de-500-mb-por-espacio.md) | Un espacio tiene como mínimo 500 MB | Aceptado |
| [ADR-029](ADR-029-texto-entendido-y-cola-de-analisis.md) | Lo entendido se guarda como texto en la base, con su propia cola | Aceptado |
| [ADR-030](ADR-030-organizar-por-envios.md) | Se organiza por envíos, y reutilizar o crear lo decide el núcleo | Aceptado |
| [ADR-031](ADR-031-versiones-y-contradicciones.md) | Versiones y contradicciones las decide el núcleo | Aceptado |
| [ADR-032](ADR-032-intencion-y-correcciones.md) | La intención sale de la forma del mensaje; corregir es responder | Aceptado |
| [ADR-033](ADR-033-indice-de-significado.md) | El índice de significado es derivado y pgvector es opcional | Aceptado |
| [ADR-034](ADR-034-pdf-con-fpdf2.md) | El PDF se genera con fpdf2 | Aceptado |
| [ADR-035](ADR-035-puertas-para-chats-externos.md) | Cualquier chat de IA entra por MCP, con clave o con OAuth, y solo lee | Aceptado |
| [ADR-036](ADR-036-depurar-conservando-lo-entendido.md) | Depurar borra las copias y conserva la ficha, el texto y la organización | Aceptado |
| [ADR-037](ADR-037-tope-de-ia-estimado.md) | El tope de IA se estima por lo alto y frena lo de fondo | Aceptado |
| [ADR-038](ADR-038-pin-de-usuario.md) | El PIN de usuario protege leer y borrar, no recibir | Aceptado |
| [ADR-039](ADR-039-parte-de-ia-por-espacio.md) | Cada espacio puede tener una parte del tope de IA | Aceptado |
| [ADR-040](ADR-040-contenido-de-un-zip.md) | Cada archivo de un ZIP es contenido del ZIP | Aceptado |
| [ADR-041](ADR-041-preguntar-lo-que-se-corrige.md) | Lo que se corrige seguido se pregunta antes de aplicarlo | Aceptado |
| [ADR-042](ADR-042-papelera-de-archivos.md) | Borrar un archivo, con papelera de 7 días | Aceptado |
| [ADR-043](ADR-043-renombrar-y-unir-temas.md) | Renombrar un tema, y unirlo con otro | Aceptado |
| [ADR-044](ADR-044-mover-un-archivo.md) | Mover un archivo entre espacios | Aceptado |
| [ADR-045](ADR-045-la-ia-propone.md) | El chat de IA propone y la persona confirma en el bot | Aceptado |
| [ADR-046](ADR-046-varias-claves.md) | Varias claves para conectar chats de IA | Aceptado |
| [ADR-047](ADR-047-estilo-por-defecto.md) | El chat externo recibe un estilo de documento por defecto | Aceptado |
| [ADR-048](ADR-048-documentos-desde-el-chat.md) | El sistema arma el documento que pide un chat | Aceptado |
| [ADR-049](ADR-049-cuentas-desde-el-bot.md) | La administración conecta otra nube desde el bot | Aceptado |
| [ADR-050](ADR-050-telegram-como-segunda-copia.md) | Un canal privado de Telegram guarda segundas copias | Aceptado |
| [ADR-051](ADR-051-desconectar-una-nube.md) | Desconectar una nube desde el bot mudando antes sus archivos | Aceptado |
| [ADR-052](ADR-052-todas-las-nubes-desde-el-bot.md) | Todas las nubes se conectan desde el bot, también en una instalación nueva | Aceptado |
| [ADR-053](ADR-053-archivos-grandes.md) | Archivos de más de 20 MB por MTProto, y cómo los entiende la IA | Aceptado |
| [ADR-054](ADR-054-conectar-sin-computador.md) | Box y Google se conectan desde el celular | Aceptado |
| [ADR-055](ADR-055-texto-ligado-al-archivo.md) | Lo que se dice de un archivo queda con él | Aceptado |
