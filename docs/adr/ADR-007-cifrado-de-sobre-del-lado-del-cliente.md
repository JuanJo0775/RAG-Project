# ADR-007 · Cifrado de sobre del lado del cliente

- **Estado:** Aceptado
- **Fecha:** 2026-12-06
- **Fuente:** SGI-SDD-001

- **Contexto:** originales en cuentas de terceros que pueden comprometerse.
- **Decisión:** clave por archivo (AES-256-GCM) cifrada con la clave maestra y guardada en la base; clave maestra con copia en gestor de contraseñas y papel.
- **Descartadas:** cifrado del proveedor; cifrado de rclone; una sola clave sin sobre.
- **Consecuencias:** un proveedor comprometido solo ve bytes cifrados; perder la clave maestra y sus copias es irrecuperable, por eso se ensaya cada trimestre.
- **Origen:** DA-03, DS-04, DS-05, SD-03.
