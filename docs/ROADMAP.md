# Roadmap técnico

## Fase 0 — Cadena de herramientas

Criterios de salida:

- `doctor.ps1` encuentra Python, cc65 y VICE.
- `build.ps1` produce un PRG reproducible.
- VICE arranca el PRG automáticamente.
- El PRG funciona en el Ultimate mediante USB.
- Los tests Python pasan.

## Fase 1 — Inventario del DSK

- Confirmar hash y variante exacta.
- Detectar formato DSK estándar o extendido.
- Reconstruir catálogo AMSDOS.
- Extraer archivos lógicos respetando bloques y extents.
- Identificar loader BASIC, direcciones `LOAD` y `CALL`.
- Construir `analysis/load_map.json`.

Entrega: informe de estructura y binarios extraídos sin modificar.

## Fase 2 — Mapa de memoria Z80

- Ejecutar el CPC con debugger.
- Registrar punto de entrada.
- Localizar descompresor y copias masivas.
- Marcar regiones de código, datos, gráficos y buffers.
- Generar un primer desensamblado con símbolos propios.

Entrega: `analysis/memory_map.md` y `analysis/symbols.json`.

## Fase 3 — Primera estancia en C64

- Capturar o reconstruir una estancia.
- Definir modo gráfico VIC-II.
- Convertir paleta.
- Crear renderer estático.
- Cargar datos generados desde `assets_generated/`.

Entrega: PRG que muestra una estancia reconocible.

## Fase 4 — Movimiento y profundidad

- Coordenadas isométricas.
- Colisión.
- Animación de Guillermo.
- Máscaras de oclusión.
- Cambio entre dos estancias.

## Fase 5 — Simulación

- Reloj.
- Adso.
- Rutas simplificadas.
- Puertas, inventario y obsequium.
- Máquina de scripts propia.

## Fase 6 — Contenido completo

- Mapa íntegro.
- Todos los personajes.
- Eventos de los siete días.
- Música y efectos SID recreados.
- Guardado/carga.
- Pruebas diferenciales.

## Fase 7 — Ediciones

- C64 estándar: 64 KB, velocidad normal.
- C64 Ultimate: caché REU y mejoras opcionales.
- Distribución PRG, D64 y quizá CRT.
