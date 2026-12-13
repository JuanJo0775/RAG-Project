# Respaldo en un disco (opcional)

No hace falta para que el sistema funcione y no queda nada instalado ni programado: es un comando
que se ejecuta a mano, en el PC que se quiera, cuando se quiera. Sirve para el caso de perder las
nubes o la base. Mientras cada archivo se guarde una sola vez en la nube
(ADR-022), este disco es su única segunda copia: conviene hacerlo con cierta frecuencia.

## Preparar un PC (una sola vez, solo si se va a usar)

Se necesita **PowerShell 7** (`pwsh`), **git** y **uv** (https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/JuanJo0775/RAG-Project.git
cd RAG-Project
uv sync                              # Python y dependencias, dentro de la carpeta del proyecto
pwsh scripts/instalar-rclone.ps1     # solo para respaldar; queda en .herramientas/
```

- **Para respaldar:** si el bot ya está activo, las cuentas se leen de la base y no hay que hacer
  nada más. Si nunca se activó, conéctalas antes con `pwsh scripts/conectar-almacen.ps1`.
- **Para recuperar:** no se necesita rclone ni las cuentas, pero sí PostgreSQL (probado con la 18).

Ten a mano, desde tu gestor de contraseñas, la **clave maestra** y la cadena de conexión de Neon
(en el panel de Neon, *Connect*, conexión directa).

## Respaldar

Conecta el disco y, desde la carpeta del proyecto, ejecuta cambiando la letra:

```powershell
pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag
```

Pide la conexión de Neon y la clave maestra; no se muestran ni se guardan. Solo baja los originales
que faltan. Debe terminar con `0 fallidos`; si no, vuelve a ejecutarlo.

## Recuperar

1. Enciende PostgreSQL (en el PC principal: `pg encender`).
2. Crea una base **vacía** (pide la contraseña del usuario `postgres`):

   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -h localhost -U postgres rag_recuperada
   ```

3. Recupera:

   ```powershell
   pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag -Restaurar C:\recuperado
   ```

   Cuando pida la conexión:
   `postgresql://postgres:TU_CONTRASEÑA@localhost:5432/rag_recuperada`
   (si la contraseña tiene `@ : / ? # %`, esos caracteres van codificados, por ejemplo `@` es `%40`).
4. Apaga PostgreSQL (`pg apagar`).

Los datos del último respaldo quedan en `rag_recuperada` y los originales, descifrados, en
`C:\recuperado`. Si se perdió Neon, usa en el paso 3 la conexión de una base nueva y vacía de Neon.

## Quitar

Borra la carpeta del proyecto. Si ya no se quiere la base recuperada:
`& "C:\Program Files\PostgreSQL\18\bin\dropdb.exe" -h localhost -U postgres rag_recuperada`.

## Cuidados

- En el disco todo va cifrado. **La clave maestra no se guarda en él**: sin ella no se abre nada.
- Los archivos recuperados quedan **sin cifrar**: bórralos cuando no los necesites.
- Lo que se borre después del respaldo sigue en el disco.
- Prueba la recuperación al menos una vez: un respaldo sin probar no es seguro.

## Las instantáneas automáticas de la base

Además de lo anterior, el bot sube solo una copia cifrada de la base a dos nubes, cada hora si algo
cambió (`instantanea-AAAAMMDD-HHMM.cifrado`; se conservan las del último día, una por día durante 30
días y una por mes durante un año). Para recuperarla: descarga la más reciente desde la web de la
nube, ponla en la carpeta `base\` de un directorio vacío y usa el paso 3 de «Recuperar» con ese
directorio en `-Disco`. Trae la base completa; los originales se quedan en las nubes.

Las copias de los originales también se comprueban solas, todas en unos dos meses; si una está dañada
y hay otra sana, se repone, y en todo caso avisa a la administración.

## El segundo factor de Control

La base guarda el secreto de la app autenticadora **sellado con la clave maestra** y las huellas
(con la clave maestra como pimienta) de los códigos de respaldo. Un respaldo de la base incluye esas
tablas (`segundo_factor`, `sesion`). Restaurar con la **misma clave maestra** deja Control igual; con
otra clave no se puede abrir y hay que correr `totp-admin --reiniciar`.
