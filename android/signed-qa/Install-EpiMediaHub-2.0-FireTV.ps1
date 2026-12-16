[CmdletBinding()]
param(
    [string]$IpAddress,
    [ValidateRange(1,65535)][int]$Port = 5555,
    [string]$AdbPath,
    [string]$ArtifactDirectory = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Package = 'de.epimediahub.app'
$ExpectedCertificate = '7939e7ddcbaba56f03d5fb0833d8a580b7797c12c4cce378ca086c46f1b36d8e'
Write-Host 'EpiMediaHub 2.0.0 - Fire TV Testinstallation (kein oeffentliches Release)' -ForegroundColor Cyan

if (-not $AdbPath) {
    $cmd = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($cmd) { $AdbPath = $cmd.Source }
    else {
        $possible = @(
            (Join-Path $PSScriptRoot 'platform-tools\adb.exe'),
            (Join-Path $HOME 'Downloads\platform-tools\adb.exe'),
            (Join-Path $HOME 'platform-tools\adb.exe'),
            'C:\platform-tools\adb.exe',
            (Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe')
        )
        $AdbPath = $possible | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
}
if (-not $AdbPath -or -not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    throw 'adb.exe nicht gefunden. Android Platform Tools installieren oder -AdbPath angeben.'
}
$AdbPath = (Resolve-Path -LiteralPath $AdbPath).Path
if (-not (Test-Path -LiteralPath $ArtifactDirectory -PathType Container)) { throw 'APK-Ordner fehlt' }
$ArtifactDirectory = (Resolve-Path -LiteralPath $ArtifactDirectory).Path
$manifest = Get-Content -Raw -LiteralPath (Join-Path $ArtifactDirectory 'candidate-manifest.json') | ConvertFrom-Json
if ($manifest.testOnly -ne $true -or $manifest.package -cne $Package -or $manifest.version -cne '2.0.0' -or $manifest.versionCode -ne 2001 -or $manifest.minSdk -ne 25 -or $manifest.certificateSha256 -ne $ExpectedCertificate) {
    throw 'Ungueltige oder nicht offiziell gepruefte Test-Build-Metadaten.'
}
if (-not $IpAddress) { $IpAddress = Read-Host 'IP-Adresse des Fire TV Stick (Einstellungen > Mein Fire TV > Info > Netzwerk)' }
$parsedIp = $null
if (-not [Net.IPAddress]::TryParse($IpAddress.Trim(), [ref]$parsedIp) -or $parsedIp.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { throw 'Bitte eine gueltige IPv4-Adresse angeben.' }
$Serial = "$($parsedIp.IPAddressToString):$Port"

function Invoke-Adb([string[]]$Arguments) {
    $savedPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $result = & $AdbPath @Arguments 2>&1
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $savedPreference }
    if ($code -ne 0) { throw "ADB-Fehler ($code): $($result -join ' ')" }
    return ($result -join "`n").Trim()
}
Write-Host "Verbindungsaufbau zu $Serial ..."
& $AdbPath connect $Serial
Write-Host 'Falls am Fernseher eine ADB-Abfrage erscheint, bitte zulassen.'
$connected = $false
for ($i=0; $i -lt 12; $i++) {
    $state = & $AdbPath -s $Serial get-state 2>$null
    if ($LASTEXITCODE -eq 0 -and ($state -join '').Trim() -eq 'device') { $connected = $true; break }
    Start-Sleep -Seconds 3
}
if (-not $connected) { throw 'Fire TV nicht autorisiert oder nicht erreichbar. ADB-Debugging und Netzwerk pruefen.' }
$manufacturer = Invoke-Adb @('-s',$Serial,'shell','getprop','ro.product.manufacturer')
$model = Invoke-Adb @('-s',$Serial,'shell','getprop','ro.product.model')
if ($manufacturer -notmatch 'Amazon' -and $model -notmatch '^AFT') { throw "Nicht als Amazon Fire TV erkannt: $manufacturer $model" }
$sdk = Invoke-Adb @('-s',$Serial,'shell','getprop','ro.build.version.sdk')
if ($sdk -notmatch '^\d+$' -or [int]$sdk -lt 25) { throw 'Android-/Fire-OS-Version nicht kompatibel (API 25 erforderlich).' }
$abiRaw = Invoke-Adb @('-s',$Serial,'shell','getprop','ro.product.cpu.abilist')
if (-not $abiRaw) { $abiRaw = Invoke-Adb @('-s',$Serial,'shell','getprop','ro.product.cpu.abi') }
$abis = $abiRaw.Split(',') | ForEach-Object { $_.Trim() }
if ($abis -contains 'arm64-v8a') { $abi = 'arm64-v8a' }
elseif ($abis -contains 'armeabi-v7a') { $abi = 'armeabi-v7a' }
else { throw "Keine unterstuetzte ARM-Architektur gemeldet: $abiRaw" }
$record = $manifest.apks.PSObject.Properties[$abi].Value
if (-not $record -or $record.file -cne "EpiMediaHub-Android-v2.0.0-$abi.apk" -or $record.sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'Passender gepruefter APK-Eintrag fehlt.' }
$apk = Join-Path $ArtifactDirectory $record.file
if (-not (Test-Path -LiteralPath $apk -PathType Leaf)) { throw "APK fehlt: $apk" }
if ((Get-Item -LiteralPath $apk).Length -ne $record.bytes -or (Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash -ne $record.sha256) { throw 'APK-Pruefsumme oder Dateigroesse ungueltig.' }

$installed = Invoke-Adb @('-s',$Serial,'shell','pm','path',$Package)
if ($installed -notmatch '(?m)^package:') { throw 'Offizielle EpiMediaHub-App nicht vorhanden. Keine Neuinstallation oder Datenmigration ohne ausdrueckliche Freigabe.' }
$before = Invoke-Adb @('-s',$Serial,'shell','dumpsys','package',$Package)
if ($before -notmatch '(?m)^\s*versionCode=(\d+)') { throw 'Installierte Versionsnummer nicht ermittelbar.' }
$oldCode = [int64]$Matches[1]
if ($oldCode -gt 2001) { throw 'Neuere Version installiert; Downgrade wird verhindert.' }
Write-Host "Geraet: $manufacturer $model | Architektur: $abi | installierter Code: $oldCode"
Write-Host 'Das bestehende Paket wird aktualisiert; keine Deinstallation, kein Loeschen von Daten.'
Write-Warning 'Testversion: Eine Rueckkehr auf 1.1.10 ist nicht ohne Weiteres moeglich. Bitte nur auf einem Testgeraet installieren.'
if ((Read-Host 'Installation bestaetigen (JA)') -cne 'JA') { Write-Host 'Abgebrochen - keine Aenderung'; exit 0 }
$result = Invoke-Adb @('-s',$Serial,'install','-r',$apk)
if ($result -notmatch '(?m)^Success\s*$') { throw "Installation nicht bestaetigt: $result" }
$after = Invoke-Adb @('-s',$Serial,'shell','dumpsys','package',$Package)
if ($after -notmatch '(?m)^\s*versionCode=2001(?:\s|$)' -or $after -notmatch '(?m)^\s*versionName=2\.0\.0\s*$') { throw 'Installierte Version nach dem Upgrade nicht bestaetigt.' }
Write-Host "ERFOLG: EpiMediaHub 2.0.0 ($abi) installiert. Bestehende Daten wurden nicht absichtlich geloescht." -ForegroundColor Green
Write-Host 'Starte die App am Fire TV und kontrolliere zuerst Lizenzen, Playlisten und Einstellungen.'
