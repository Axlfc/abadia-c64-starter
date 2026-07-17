# Primera pantalla CPC → C64

Archivos:

- `tools/cpc_mode1_to_c64_mc.py`: convierte el PNG diagnóstico CPC Mode 1.
- `src/parchment_demo.c`: configura bitmap multicolor VIC-II.
- `src/parchment_assets.s`: incrusta los tres binarios.
- `scripts/build-parchment.sh`: genera `build/parchment_demo.prg`.
- `scripts/run-parchment.sh`: abre el PRG en VICE.

La conversión usa:

- fondo C64 negro;
- color 01 blanco;
- color 10 rojo;
- color 11 cian;
- bitmap en `$2000`;
- screen RAM en `$0400`;
- Color RAM en `$D800`.

El CPC Mode 1 tiene 320 píxeles lógicos horizontales. El bitmap
multicolor del C64 tiene 160 píxeles lógicos anchos, por lo que cada pareja
horizontal CPC se resuelve en un píxel multicolor.
