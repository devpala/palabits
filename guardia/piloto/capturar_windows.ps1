# Captura de tráfico para el piloto de PalaBits Guard, con lo que trae Windows (pktmon). No baja nada.
# Necesita permisos de administrador. Solo ve el tráfico de ESTA compu, y guarda 128 bytes por paquete
# (alcanza para encabezados + los primeros 8 bytes de contenido que usa el modelo).
#
#   1) Tráfico normal durante $Minutos minutos -> normal.pcapng
#   2) Escaneo de puertos propio, solo contra el router de casa (la puerta de enlace) -> escaneo.pcapng
#
# Las capturas quedan FUERA del repo, en Documentos\palabits-piloto.
param(
    [int]$Minutos = 120,
    [string]$Carpeta = "$env:USERPROFILE\Documents\palabits-piloto"
)

New-Item -ItemType Directory -Force $Carpeta | Out-Null
$log = Join-Path $Carpeta "captura.log"
function Anotar($t) { "$(Get-Date -Format s)  $t" | Out-File $log -Append -Encoding utf8 }

function Capturar($nombre, [scriptblock]$mientras) {
    $etl = Join-Path $Carpeta "$nombre.etl"
    $pcap = Join-Path $Carpeta "$nombre.pcapng"
    pktmon stop *> $null
    pktmon filter remove *> $null
    Anotar "inicio $nombre"
    pktmon start --capture --comp nics --pkt-size 128 --file-name $etl --file-size 4096 *>> $log
    & $mientras
    pktmon stop *>> $log
    pktmon etl2pcap $etl --out $pcap *>> $log
    Remove-Item $etl -ErrorAction SilentlyContinue
    Anotar "fin $nombre -> $pcap"
}

Capturar "normal" { Start-Sleep -Seconds ($Minutos * 60) }

$router = (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1).IPv4DefaultGateway.NextHop
Anotar "escaneo contra el router $router (puertos 1-1024)"
"$router" | Out-File (Join-Path $Carpeta "ip_escaneada.txt") -Encoding ascii
Capturar "escaneo" {
    Start-Sleep -Seconds 30
    foreach ($p in 1..1024) {
        $c = New-Object System.Net.Sockets.TcpClient
        try { $null = $c.ConnectAsync($router, $p).Wait(150) } catch {}
        $c.Close()
    }
    Start-Sleep -Seconds 30
}
Anotar "listo"
