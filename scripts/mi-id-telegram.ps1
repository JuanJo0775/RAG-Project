# Muestra tu identificador numérico de Telegram. Antes, escríbele cualquier cosa a tu bot.
# El token se pide aquí y no se guarda. Solo sirve mientras el bot no tenga webhook.
$ErrorActionPreference = 'Stop'
$token = [Net.NetworkCredential]::new('', (Read-Host 'Token del bot (no se muestra)' -AsSecureString)).Password.Trim()
try {
    $respuesta = Invoke-RestMethod "https://api.telegram.org/bot$token/getUpdates"
}
catch {
    # El error original incluye la dirección, y con ella el token: no se muestra.
    Write-Host 'Telegram no aceptó la consulta. Revisa el token y que el bot no tenga webhook.'
    exit 1
}
$personas = $respuesta.result.message.from | Where-Object { $_ -and -not $_.is_bot } |
    Sort-Object id -Unique
if (-not $personas) {
    Write-Host 'No hay mensajes. Escríbele algo a tu bot en Telegram y repite.'
    exit 1
}
foreach ($persona in $personas) { Write-Host "$($persona.first_name): $($persona.id)" }
