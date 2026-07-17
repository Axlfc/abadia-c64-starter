$ErrorActionPreference = "Stop"

function Resolve-C1541 {
    $cmd = Get-Command "c1541.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    if ($env:VICE_HOME) {
        $candidates = @(
            (Join-Path $env:VICE_HOME "bin\c1541.exe"),
            (Join-Path $env:VICE_HOME "c1541.exe")
        )
        foreach ($candidate in $candidates) {
            if (Test-Path $candidate) {
                return (Resolve-Path $candidate).Path
            }
        }
    }

    throw "No se encuentra c1541.exe. Configura VICE_HOME o PATH."
}

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$prg = Join-Path $root "build\abadia_poc.prg"
$d64 = Join-Path $root "build\abadia_poc.d64"

if (-not (Test-Path $prg)) {
    & (Join-Path $PSScriptRoot "build.ps1")
}

if (Test-Path $d64) {
    Remove-Item $d64
}

$c1541 = Resolve-C1541
& $c1541 -format "abadia,64" d64 $d64 -write $prg "abadia-poc"
if ($LASTEXITCODE -ne 0) {
    throw "c1541 terminó con código $LASTEXITCODE"
}

Write-Host "D64 generado: $d64" -ForegroundColor Green
