$ErrorActionPreference = "Stop"

function Find-Executable {
    param(
        [string]$Name,
        [string[]]$Candidates = @()
    )

    $fromPath = Get-Command $Name -ErrorAction SilentlyContinue
    if ($fromPath) {
        return $fromPath.Source
    }

    foreach ($candidate in $Candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return (Resolve-Path $candidate).Path
        }
    }

    return $null
}

function Home-Candidates {
    param(
        [string]$Home,
        [string[]]$RelativePaths
    )

    if (-not $Home) {
        return @()
    }

    return @($RelativePaths | ForEach-Object { Join-Path $Home $_ })
}

$python = Find-Executable "python.exe"
$git = Find-Executable "git.exe"
$cl65 = Find-Executable "cl65.exe" (Home-Candidates $env:CC65_HOME @("bin\cl65.exe", "cl65.exe"))
$x64sc = Find-Executable "x64sc.exe" (Home-Candidates $env:VICE_HOME @("bin\x64sc.exe", "x64sc.exe"))
$c1541 = Find-Executable "c1541.exe" (Home-Candidates $env:VICE_HOME @("bin\c1541.exe", "c1541.exe"))
$mame = Find-Executable "mame.exe" (Home-Candidates $env:MAME_HOME @("mame.exe"))

$rows = @(
    [PSCustomObject]@{ Tool = "Python"; Required = $true; Path = $python }
    [PSCustomObject]@{ Tool = "Git"; Required = $true; Path = $git }
    [PSCustomObject]@{ Tool = "cc65 / cl65"; Required = $true; Path = $cl65 }
    [PSCustomObject]@{ Tool = "VICE / x64sc"; Required = $true; Path = $x64sc }
    [PSCustomObject]@{ Tool = "VICE / c1541"; Required = $false; Path = $c1541 }
    [PSCustomObject]@{ Tool = "MAME"; Required = $false; Path = $mame }
)

$rows | Format-Table -AutoSize

$missingRequired = $rows | Where-Object { $_.Required -and -not $_.Path }
if ($missingRequired) {
    Write-Host ""
    Write-Error "Faltan herramientas obligatorias. Revisa CC65_HOME, VICE_HOME y PATH."
}

Write-Host "Entorno mínimo correcto." -ForegroundColor Green
