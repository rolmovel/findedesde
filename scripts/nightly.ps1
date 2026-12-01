param(
    [string]$Python = "python",
    [string]$Config = ""
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$env:PYTHONIOENCODING = "utf-8"

$comando = @("-m", "viajes", "scan")
if ($Config) { $comando += @("--config", $Config) }
& $Python @comando
if ($LASTEXITCODE -ne 0) { throw "El escaneo falló (código $LASTEXITCODE)" }

$comando = @("-m", "viajes", "publish")
if ($Config) { $comando += @("--config", $Config) }
& $Python @comando
if ($LASTEXITCODE -ne 0) { throw "La publicación falló (código $LASTEXITCODE)" }

Write-Output "Listo. Kits en $raiz\out"
