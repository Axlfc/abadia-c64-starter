$ErrorActionPreference = "Stop"

function Resolve-X64sc {
    $cmd = Get-Command "x64sc.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    if ($env:VICE_HOME) {
        $candidates = @(
            (Join-Path $env:VICE_HOME "bin\x64sc.exe"),
            (Join-Path $env:VICE_HOME "x64sc.exe")
        )
        foreach ($candidate in $candidates) {
            if (Test-Path $candidate) {
                return (Resolve-Path $candidate).Path
            }
        }
    }

    throw "No se encuentra x64sc.exe. Configura VICE_HOME o PATH."
}

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$prg = Join-Path $root "build\abadia_poc.prg"

if (-not (Test-Path $prg)) {
    & (Join-Path $PSScriptRoot "build.ps1")
}

$x64sc = Resolve-X64sc
Write-Host "Ejecutando $prg en VICE"
& $x64sc -autostart $prg
