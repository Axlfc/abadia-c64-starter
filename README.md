# CachyOS / Arch Linux

Empieza por [`README-CACHYOS.md`](README-CACHYOS.md) y utiliza los scripts `.sh`.

---

# Abadía C64 — laboratorio de port asistido por Python

Entorno inicial para investigar la versión Amstrad CPC de 64 KB y construir una
reimplementación nativa para Commodore 64 / C64 Ultimate.

Este repositorio **no incluye el juego original ni assets protegidos**. El usuario
aporta su propia imagen `.DSK`, que se guarda en `originals/` y queda excluida de Git.

## Objetivo inmediato

El primer hito no es portar el juego entero. Es demostrar una cadena reproducible:

1. Verificar y analizar el `.DSK`.
2. Compilar un `.PRG` nativo con cc65.
3. Ejecutarlo automáticamente en VICE.
4. Probarlo en el C64 Ultimate mediante USB.
5. Extraer después una primera estancia y recrearla en VIC-II.

## Requisitos para Windows 11

- Python 3.11 o superior.
- Git.
- cc65 descomprimido, por ejemplo, en `C:\retro\cc65`.
- VICE descomprimido, por ejemplo, en `C:\retro\vice`.
- Opcional: MAME para investigar el CPC con debugger.

Variables recomendadas para PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("CC65_HOME", "C:\retro\cc65", "User")
[Environment]::SetEnvironmentVariable("VICE_HOME", "C:\retro\vice", "User")
[Environment]::SetEnvironmentVariable("MAME_HOME", "C:\retro\mame", "User")
```

Cierra y abre PowerShell después de establecerlas.

## Puesta en marcha

```powershell
git init
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt

.\scripts\doctor.ps1
.\scripts\build.ps1
.\scripts\run-vice.ps1
```

El programa de prueba permite mover `@` con un joystick conectado al puerto 2.
El botón de disparo cambia el borde.

## Analizar la imagen original

Coloca el archivo como:

```text
originals/abadia64.dsk
```

Después:

```powershell
python tools\hash_original.py originals\abadia64.dsk
python tools\dsk_inspect.py originals\abadia64.dsk `
  --json build\dsk_report.json `
  --dump-sectors build\cpc_sectors
```

El inspector reconoce imágenes DSK estándar y extendidas, enumera pistas y
sectores, calcula hashes y busca candidatos de directorio AMSDOS mediante heurísticas.

## Crear una imagen D64

```powershell
.\scripts\package-d64.ps1
```

Genera `build\abadia_poc.d64` cuando `c1541.exe` está disponible en VICE.

## Copiar al C64 Ultimate

Monta un pendrive y ejecuta:

```powershell
.\scripts\deploy-usb.ps1 -Destination "E:\"
```

Desde el navegador del Ultimate selecciona el `.PRG` o monta el `.D64`.

## Investigación de la versión CPC

Con MAME instalado y el conjunto de ROMs correspondiente:

```powershell
.\scripts\run-cpc-reference.ps1
```

El script abre el CPC 6128 con debugger y monta la imagen indicada. La parte de
ingeniería inversa se documentará en `analysis/`, sin modificar el original.

## Orden de trabajo

Consulta `docs/ROADMAP.md`. La regla principal es mantener separados:

- `originals/`: material de referencia no versionado.
- `analysis/`: informes, mapas de memoria y etiquetas.
- `src/`: implementación C64 propia.
- `assets_generated/`: datos convertidos o recreados.
- `build/`: artefactos generados.
