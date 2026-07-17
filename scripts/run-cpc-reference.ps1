param(
    [string]$Dsk = ""
)

$ErrorActionPreference = "Stop"

function Resolve-Mame {
    $cmd = Get-Command "mame.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    if ($env:MAME_HOME) {
        $candidate = Join-Path $env:MAME_HOME "mame.exe"
        if (Test-Path $candidate) {
            return (Resolve-Path $candidate).Path
        }
    }

    throw "No se encuentra mame.exe. Configura MAME_HOME o PATH."
}

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
if (-not $Dsk) {
    $Dsk = Join-Path $root "originals\abadia64.dsk"
}

if (-not (Test-Path $Dsk)) {
    throw "No existe la imagen DSK: $Dsk"
}

$mame = Resolve-Mame
Write-Host "Abriendo CPC 6128 con debugger. MAME puede requerir sus ROMs en rompath."
& $mame cpc6128 -flop1 $Dsk -debug
