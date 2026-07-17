# Puesta en marcha en CachyOS / Arch Linux

No necesitas las variables de entorno ni los scripts PowerShell de Windows.

## Instalación automática

```bash
chmod +x scripts/*.sh
./scripts/bootstrap-cachyos.sh
```

El bootstrap instala las dependencias básicas mediante `pacman`, crea `.venv`,
instala los tests y compila cc65 localmente en `.tools/cc65`.

MAME es opcional:

```bash
./scripts/bootstrap-cachyos.sh --with-mame
```

## Verificación, compilación y ejecución

```bash
./scripts/doctor.sh
source .venv/bin/activate
pytest
./scripts/build.sh
./scripts/run-vice.sh
```

## Crear D64

```bash
./scripts/package-d64.sh
```

## Analizar el original

Coloca la imagen autorizada en `originals/abadia64.dsk` y ejecuta:

```bash
python tools/hash_original.py originals/abadia64.dsk
python tools/dsk_inspect.py originals/abadia64.dsk \
  --json build/dsk_report.json \
  --dump-sectors build/cpc_sectors
```

## Copiar al USB del Ultimate

```bash
lsblk -f
./scripts/deploy-usb.sh "/run/media/$USER/ULTIMATE"
```

## Comandos manuales equivalentes

```bash
sudo pacman -Syu --needed base-devel git python python-pip vice
mkdir -p .tools
git clone https://github.com/cc65/cc65.git .tools/cc65
make -C .tools/cc65 -j"$(nproc)"
```

MAME se instala más adelante con:

```bash
sudo pacman -S --needed mame
```
