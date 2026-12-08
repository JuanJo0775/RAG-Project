# Respaldo opcional en un disco. Las claves se escriben aquí, solo las ve este proceso y no se guardan.
# Respaldar:  pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag
# Restaurar:  pwsh scripts/respaldar-a-disco.ps1 -Disco E:\respaldo-rag -Restaurar C:\recuperado
param([Parameter(Mandatory)] [string]$Disco, [string]$Restaurar)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent

function Read-Secreto([string]$Pregunta) {
    $valor = Read-Host "$Pregunta (no se muestra)" -AsSecureString
    return [Net.NetworkCredential]::new('', $valor).Password.Trim()
}

$destino = $Restaurar ? 'una base VACÍA donde restaurar' : 'la base publicada (Neon)'
if (-not $Restaurar) {
    $rclone = Join-Path $raiz '.herramientas\rclone.exe'
    if (-not (Test-Path $rclone)) { throw 'Falta rclone: ejecuta antes scripts/instalar-rclone.ps1' }
}
$disco = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Disco)
$variables = 'RAG_DATABASE_URL', 'RAG_CLAVE_MAESTRA', 'RAG_RCLONE', 'RAG_RCLONE_CONFIG'
$antes = @{}
foreach ($nombre in $variables) { $antes[$nombre] = [Environment]::GetEnvironmentVariable($nombre) }
try {
    $env:RAG_DATABASE_URL = Read-Secreto "Cadena de conexión de $destino"
    $env:RAG_CLAVE_MAESTRA = Read-Secreto 'Clave maestra'
    if ($Restaurar) {
        $salida = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Restaurar)
        uv run --directory $raiz python -m rag restaurar $disco $salida
    }
    else {
        $env:RAG_RCLONE = $rclone
        $env:RAG_RCLONE_CONFIG = Join-Path $raiz 'secrets\rclone.conf'
        uv run --directory $raiz python -m rag respaldar $disco
    }
    $codigo = $LASTEXITCODE
}
finally {
    foreach ($nombre in $variables) { [Environment]::SetEnvironmentVariable($nombre, $antes[$nombre]) }
}
exit $codigo
