# Milestone: pergamino C64 hires

Este paquete sustituye el prototipo multicolor por una conversión directa:

```
RAM CPC Mode 1
    -> índices de tinta 0..3
    -> selección de dos colores por celda 8x8
    -> bitmap hires 320x200
    -> PRG nativo C64
```

## Correspondencia inicial

La comparación visual entre MAME y la captura diagnóstica indica:

- ink 0: pergamino salmón -> C64 light red (10)
- ink 1: fondo rojo oscuro -> C64 brown (9)
- ink 2: texto/contorno negro -> C64 black (0)
- ink 3: iniciales rojas -> C64 red (2)

## Uso

```bash
./scripts/generate-parchment-hires.sh
./scripts/report-parchment-hires.sh
./scripts/build-parchment-hires.sh
./scripts/run-parchment-hires-vice.sh
```

Para el Ultimate 64:

```bash
./scripts/run-parchment-hires-ultimate.sh
```

Host por defecto: `192.168.1.64`.

## Archivos generados

- `parchment_hires_bitmap.bin`: 8000 bytes.
- `parchment_hires_screen.bin`: 1000 bytes.
- `parchment_hires_inks.bin`: índices CPC, 64000 bytes.
- `parchment_hires_preview.png`: vista previa C64.
- `parchment_hires_conflict_mask.png`: celdas de más de dos tintas.
- `parchment_hires_conflicts.json`: diagnóstico completo.

Las celdas conflictivas no se ocultan: quedan registradas para resolverlas
después mediante ajuste de glifos, sprites hires o separación del texto.
