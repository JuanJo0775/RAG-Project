# ADR-023 · Espacios privados y compartidos con política por espacio

- **Estado:** Aceptado; reemplazado en parte por ADR-024 (cuota por usuario, espacios creados por el usuario)
- **Fecha:** 2026-12-11
- **Fuente:** SGI-AMP-001

- **Contexto:** hasta 3 personas hoy, con miras a ofrecerse como servicio; comparten un grupo de almacenamiento limitado y un tope de IA; algunos trabajan juntos y otros necesitan un espacio propio.
- **Decisión:** espacios privados (uno como máximo por usuario, creado solo si el administrador del sistema aprueba la solicitud) y compartidos (creados por el administrador del sistema; su administrador puede invitar dentro del máximo de miembros, y el invitado solo accede a ese espacio). Cada espacio tiene política propia: cuota física (5 GB por defecto), copias 1 o 2 (ADR-022), tipos, tamaño máximo (50 MB), parte del tope de IA, sensible y máximo de miembros (5), aplicada en E1 con reserva atómica y verificada en E2 por contenido. Un espacio activo por conversación.
- **Descartadas:** privado automático para todo invitado (el usuario lo quiere a pedido); cuota por usuario (no sirve para compartidos); impedir que la suma de cuotas supere la capacidad (desperdicia espacio); buscar en varios espacios a la vez (mezcla contextos).
- **Consecuencias:** el administrador controla el crecimiento sin ver contenido ajeno; con 2 copias el espacio útil de la cuota baja a la mitad; nuevas tablas (política, reservas, uso, solicitudes, sesión) y comandos de administración.
- **Origen:** AC-24, SGI-AMP-001; amplía ADR-014, ADR-019 y ADR-022; adelanta RQF-50.
