# I1 (primera parte) · Almacén de originales: diseño

Estado: aprobado (07-dic-2026). Requisitos: RQF-02, RQF-03, RNF-22, RNF-25, RNF-27, RNF-29. Base: C02,
ADR-006, ADR-007, ADR-019.

## Intención

Guardar un archivo cifrado en dos proveedores distintos y comprobar ambas copias antes de darlo por
conservado. Telegram (segunda parte de I1) solo tendrá que entregarle el archivo.

## Cuentas

Gmail (5 GB; 15 al verificar el teléfono), MEGA (20 GB) y Box (10 GB, archivos de hasta 250 MB).
Con dos copias en proveedores distintos: unos 15 GB útiles hoy y 22 con Gmail verificado.

## Enfoques

| Opción | A favor | En contra |
| --- | --- | --- |
| **A. rclone para las tres** (elegida) | Una herramienta | Binario en la imagen; MEGA puede bloquear |
| B. APIs y librerías de Python | Todo en el código | Sin librería fiable de MEGA |
| C. Mezcla | Menos rclone | Dos caminos |

## Diseño

- Puerto `CuentaDeAlmacen`: subir, bajar, borrar y espacio libre. Adaptador: un proceso de rclone
  por operación, con tiempo límite; nunca `mount`, `serve` ni `rcd`.
- Caso de uso `conservar`: cifra con una clave por archivo (AES-256-GCM) protegida por la clave
  maestra; elige dos proveedores distintos por espacio libre; sube; baja y compara la huella de cada
  copia. Solo con dos copias verificadas el archivo queda conservado. Repetirlo no duplica.
- Tablas `archivo` y `copia`, con seguridad por filas.
- El nombre del objeto es un HMAC de la huella, para que el proveedor no pueda reconocer un archivo
  conocido por su nombre, más un sufijo de cada cifrado, para que dos envíos a la vez no se pisen.
- **Duplicados solo dentro de un espacio** (cambia C01, caso 14): compartirlos entre espacios exige
  una tabla sin aislamiento y deja adivinar qué tiene otro. Cuesta repetir el archivo.
- Credenciales: en local, `secrets/rclone.conf`. En Render, cifradas en la base, porque Box entrega
  un permiso nuevo en cada renovación y el disco se borra al reiniciar.
- Antes de guardar nada real: identificador propio de Google (creado el 07-dic-2026, proyecto `rag-almacen`;
  en modo de prueba vence a los 7 días: publicarlo exige página principal y política de privacidad) y clave
  maestra con sus dos copias. Con `drive.file`, un identificador no ve lo que subió otro.
- Imagen: rclone 1.76.0 con huella fijada, para x86 y Arm.
- Pruebas: cuentas falsas en memoria y rclone real contra carpetas locales; las cuentas reales solo
  se tocan con `scripts/probar-almacen.ps1`.
- Dependencia nueva: `cryptography`.

## Riesgo a probar primero

Que las tres cuentas respondan desde este equipo, y después desde Render (sobre todo MEGA).

## Fuera de esta parte

Telegram, depuración, verificación mensual, instantáneas de la base.
