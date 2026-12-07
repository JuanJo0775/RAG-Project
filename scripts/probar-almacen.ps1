# Sube un archivo ficticio a cada cuenta conectada, lo baja, compara su huella y lo borra.
# No muestra claves.
param([string]$Config)
$raiz = Split-Path $PSScriptRoot -Parent
$rclone = Join-Path $raiz '.herramientas\rclone.exe'
if (-not $Config) { $Config = Join-Path $raiz 'secrets\rclone.conf' }
if (-not (Test-Path $Config)) { Write-Host 'No hay cuentas conectadas.'; exit 1 }
$comunes = '--config', $Config, '--cache-dir', (Join-Path $raiz '.herramientas\cache'),
    '--retries', '1', '--low-level-retries', '2', '--timeout', '60s',
    '--drive-use-trash=false', '--mega-hard-delete'

$temporal = Join-Path ([IO.Path]::GetTempPath()) "rag-prueba-$([guid]::NewGuid())"
New-Item -ItemType Directory $temporal | Out-Null
$fallos = 0
try {
    $origen = Join-Path $temporal 'origen.bin'
    [IO.File]::WriteAllBytes($origen, [Security.Cryptography.RandomNumberGenerator]::GetBytes(1MB))
    $huella = (Get-FileHash $origen).Hash
    foreach ($remoto in (& $rclone listremotes @comunes)) {
        $objeto = "${remoto}rag-prueba/objeto.bin"
        $vuelta = Join-Path $temporal "$($remoto.TrimEnd(':')).bin"
        $reloj = [Diagnostics.Stopwatch]::StartNew()
        & $rclone copyto $origen $objeto @comunes
        $subida = $LASTEXITCODE -eq 0
        if ($subida) { & $rclone copyto $objeto $vuelta @comunes }
        $igual = (Test-Path $vuelta) -and (Get-FileHash $vuelta).Hash -eq $huella
        if ($subida) { & $rclone purge "${remoto}rag-prueba" @comunes }
        $borrado = $subida -and $LASTEXITCODE -eq 0
        $bien = $igual -and $borrado
        if (-not $bien) { $fallos++ }
        Write-Host ('{0,-12} subir:{1} bajar-igual:{2} borrar:{3} {4:n0}s' -f
            $remoto, $subida, $igual, $borrado, $reloj.Elapsed.TotalSeconds)
        & $rclone about $remoto @comunes
    }
}
finally { Remove-Item $temporal -Recurse -Force }
exit $fallos
