# Respaldo en un disco (opcional)

No hace falta para que el sistema funcione. Sirve para el caso de perder las nubes o la base: es una
tercera copia que está desconectada.

## Respaldar

Conecta el disco y ejecuta, cambiando la letra:

```powershell
pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag
```

Pide la cadena de conexión de Neon y la clave maestra. Ninguna se guarda. Solo baja los originales
que faltan, así que las siguientes veces tarda poco. Si termina diciendo que algo falló, vuelve a
ejecutarlo.

## Recuperar

Necesitas el disco, la clave maestra y una base PostgreSQL **vacía** (en este PC, con `pg encender`):

```powershell
pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag -Restaurar C:\recuperado
```

Carga los datos del último respaldo y deja los originales descifrados en la carpeta indicada. No usa
las nubes.

## Cuidados

- En el disco todo va cifrado. **La clave maestra no se guarda en él**: sin ella no se abre nada.
- Los archivos recuperados quedan **sin cifrar**: bórralos cuando no los necesites.
- Lo que se borre después del respaldo sigue en el disco.
- Prueba la recuperación al menos una vez: un respaldo sin probar no es seguro.
