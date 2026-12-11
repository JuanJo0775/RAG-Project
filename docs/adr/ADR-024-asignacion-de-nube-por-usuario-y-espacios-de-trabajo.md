# ADR-024 · Asignación de nube por usuario y espacios de trabajo

- **Estado:** Aceptado; reemplaza en parte a ADR-023
- **Fecha:** 2026-12-11
- **Fuente:** SGI-AMP-002

- **Contexto:** el sistema debe funcionar como los espacios de trabajo de otras aplicaciones: cada persona separa su información (trabajo, estudio) en espacios aislados y comparte algunos, con nube limitada que la administración reparte.
- **Decisión:** la administración da a cada usuario una asignación de nube (5 GB por defecto) y límites (2 espacios, 3 personas por compartido, tipos, tamaño máximo, si puede usar 2 copias). El usuario crea sus espacios, privados o compartidos, cada uno con un tamaño fijo dentro de su asignación, y es su administrador. Solo invita a usuarios ya activos; quitar a un miembro corta su acceso al instante. Las personas nuevas entran por invitación de la administración o por solicitud aprobada (apagada por defecto); al aprobarlas se crea su primer privado con toda la asignación.
- **Descartadas:** cuota por espacio fijada por la administración (ADR-023: la administración no debe micro gestionar); una bolsa común sin tamaño por espacio (mezcla el crecimiento de espacios que el usuario quiere separados); convertir el privado en compartido al invitar sin confirmación (expone todo el historial); que el dueño invite a personas nuevas (abre el sistema sin control de la administración).
- **Consecuencias:** lo que suben los miembros cuenta en la nube del dueño; la administración ve asignado frente a nube real sin ver contenido; nuevas tablas de solicitudes y estados de usuario; `/espacio` entra en esta entrega.
- **Origen:** AC-25, SGI-AMP-002; reemplaza en ADR-023 la cuota por espacio, la creación de compartidos solo por la administración y el privado solo a pedido.
