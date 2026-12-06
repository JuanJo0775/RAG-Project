# Crea el rol y la base locales para desarrollo y escribe .env.
# psql pide la contraseña del usuario postgres; la del rol nuevo se genera sola y no se muestra.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
$entorno = Join-Path $raiz '.env'
if (Test-Path $entorno) { throw ".env ya existe: no se sobrescribe. Muévelo o bórralo y repite." }

$servicio = 'postgresql-x64-18'
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
$estabaApagado = (Get-Service $servicio).Status -ne 'Running'
if ($estabaApagado) { Start-Service $servicio }
try {
    $clave = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
    @"
SELECT 'CREATE ROLE rag' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rag')\gexec
ALTER ROLE rag LOGIN CREATEDB CREATEROLE PASSWORD '$clave';
SELECT 'CREATE DATABASE rag_dev OWNER rag'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'rag_dev')\gexec
"@ | & $psql -h 127.0.0.1 -U postgres -d postgres -v ON_ERROR_STOP=1 -q
    if ($LASTEXITCODE -ne 0) { throw 'psql falló; no se escribió .env' }
    Set-Content $entorno "RAG_DATABASE_URL=postgresql://rag:$clave@127.0.0.1:5432/rag_dev"
    Write-Host 'Listo: base rag_dev creada y .env escrito.'
}
finally {
    if ($estabaApagado) { Stop-Service $servicio }
}
