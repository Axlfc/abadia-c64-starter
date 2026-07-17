$ErrorActionPreference = "Stop"

function Resolve-Cl65 {
    $cmd = Get-Command "cl65.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    if ($env:CC65_HOME) {
        $candidates = @(
            (Join-Path $env:CC65_HOME "bin\cl65.exe"),
            (Join-Path $env:CC65_HOME "cl65.exe")
        )
        foreach ($candidate in $candidates) {
            if (Test-Path $candidate) {
                return (Resolve-Path $candidate).Path
            }
        }
    }

    throw "No se encuentra cl65.exe. Configura CC65_HOME o PATH."
}

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$build = Join-Path $root "build"
$source = Join-Path $root "src\main.c"
$output = Join-Path $build "abadia_poc.prg"

New-Item -ItemType Directory -Force -Path $build | Out-Null
$cl65 = Resolve-Cl65

Write-Host "Compilando con $cl65"
& $cl65 -Oirs -t c64 -o $output $source
if ($LASTEXITCODE -ne 0) {
    throw "cc65 terminó con código $LASTEXITCODE"
}

$hash = Get-FileHash $output -Algorithm SHA256
$size = (Get-Item $output).Length

Write-Host "PRG generado: $output" -ForegroundColor Green
Write-Host "Tamaño: $size bytes"
Write-Host "SHA256: $($hash.Hash)"
