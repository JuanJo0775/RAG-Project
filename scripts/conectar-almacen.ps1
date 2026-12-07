# Conecta las cuentas del almacén. Las claves se escriben aquí y quedan en secrets/rclone.conf,
# que no se sube a git. Uso: pwsh scripts/conectar-almacen.ps1 [gmail|mega|box|todas]
param([ValidateSet('todas', 'gmail', 'mega', 'box')] [string]$Cuenta = 'todas')
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
$rclone = Join-Path $raiz '.herramientas\rclone.exe'
if (-not (Test-Path $rclone)) { throw 'Falta rclone: ejecuta antes scripts/instalar-rclone.ps1' }
New-Item -ItemType Directory -Force (Join-Path $raiz 'secrets') | Out-Null
$comunes = '--config', (Join-Path $raiz 'secrets\rclone.conf'),
    '--cache-dir', (Join-Path $raiz '.herramientas\cache')

function Get-Permiso([string]$Servicio, [string[]]$Opciones) {
    Write-Host "`nCopia el enlace que aparece abajo y ábrelo en el navegador de las cuentas del RAG."
    $salida = & $rclone authorize $Servicio @Opciones --auth-no-open-browser @comunes
    if ($LASTEXITCODE -ne 0) { throw "No se autorizó $Servicio" }
    $texto = ($salida -join "`n")
    if ($texto -notmatch '(?s)--->\s*(.+?)\s*<---') { throw "rclone no devolvió el permiso de $Servicio" }
    $permiso = $Matches[1]
    if ($permiso.StartsWith('{')) { return $permiso }
    $b64 = $permiso.Replace('-', '+').Replace('_', '/')
    $b64 = $b64.PadRight($b64.Length + (4 - $b64.Length % 4) % 4, '=')
    return ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64)) | ConvertFrom-Json).token
}

function New-Remoto([string]$Nombre, [string]$Tipo, [string[]]$Valores) {
    & $rclone config create $Nombre $Tipo @Valores --no-output @comunes
    if ($LASTEXITCODE -ne 0) { throw "No se guardó $Nombre" }
    Write-Host "$Nombre conectado."
}

if ($Cuenta -in 'todas', 'gmail') {
    # Credencial propia (Google Cloud > Google Auth Platform > Clientes): la compartida de rclone
    # se queda sin cuota. drive.file: rclone solo ve los archivos que él mismo crea.
    $id = (Read-Host "`nID de cliente de Google").Trim()
    $secreto = [Net.NetworkCredential]::new('', (Read-Host 'Secreto del cliente (no se muestra)' -AsSecureString)).Password.Trim()
    if (-not $id -or -not $secreto) { throw 'Faltan el ID o el secreto del cliente de Google' }
    $json = @{ scope = 'drive.file'; client_id = $id; client_secret = $secreto } | ConvertTo-Json -Compress
    $opciones = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    $token = Get-Permiso drive @($opciones.TrimEnd('=').Replace('+', '-').Replace('/', '_'))
    New-Remoto rag-gmail drive @('scope=drive.file', "client_id=$id", "client_secret=$secreto",
        "token=$token", 'config_refresh_token=false')
}
if ($Cuenta -in 'todas', 'box') {
    $token = Get-Permiso box @()
    New-Remoto rag-box box @("token=$token", 'config_refresh_token=false')
}
if ($Cuenta -in 'todas', 'mega') {
    $correo = Read-Host "`nCorreo de la cuenta de MEGA"
    $clave = Read-Host 'Contraseña de MEGA (no se muestra)' -AsSecureString
    $oculta = [Net.NetworkCredential]::new('', $clave).Password | & $rclone obscure -
    New-Remoto rag-mega mega @("user=$correo", "pass=$oculta", '--no-obscure')
}
Write-Host "`nListo. Falta probar: pwsh scripts/probar-almacen.ps1"
