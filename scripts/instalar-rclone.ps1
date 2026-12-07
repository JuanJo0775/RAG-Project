# Descarga rclone solo para este proyecto (.herramientas/, fuera de git) y verifica su huella.
# No toca el PATH ni instala nada en el sistema. Para quitarlo, borra la carpeta .herramientas.
$ErrorActionPreference = 'Stop'
$version = '1.76.0'
$huella = '8b4fd2737ade4e70c057ef4a49deb7cffe94b0fb9d7587c189d149823f21a1dc'
$nombre = "rclone-v$version-windows-amd64"

$destino = Join-Path (Split-Path $PSScriptRoot -Parent) '.herramientas'
$zip = Join-Path $destino "$nombre.zip"
New-Item -ItemType Directory -Force $destino | Out-Null
Invoke-WebRequest "https://github.com/rclone/rclone/releases/download/v$version/$nombre.zip" -OutFile $zip
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $huella) {
    Remove-Item $zip
    throw 'La huella de la descarga no coincide: no se instala.'
}
Expand-Archive $zip -DestinationPath $destino -Force
Copy-Item (Join-Path $destino "$nombre\rclone.exe") (Join-Path $destino 'rclone.exe') -Force
Remove-Item $zip
Remove-Item (Join-Path $destino $nombre) -Recurse
Write-Host "rclone $version listo en .herramientas"
