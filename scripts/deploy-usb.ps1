param(
    [Parameter(Mandatory = $true)]
    [string]$Destination
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$prg = Join-Path $root "build\abadia_poc.prg"
$d64 = Join-Path $root "build\abadia_poc.d64"

if (-not (Test-Path $Destination)) {
    throw "El destino no existe: $Destination"
}
if (-not (Test-Path $prg)) {
    throw "No existe $prg. Ejecuta scripts\build.ps1."
}

Copy-Item $prg -Destination $Destination -Force
if (Test-Path $d64) {
    Copy-Item $d64 -Destination $Destination -Force
}

Write-Host "Artefactos copiados a $Destination" -ForegroundColor Green
