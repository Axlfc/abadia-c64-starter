#include <stdint.h>
#include <string.h>

#define CPU_PORT    (*(volatile uint8_t *)0x0001u)

#define CIA2_PRA    (*(volatile uint8_t *)0xDD00u)
#define CIA2_DDRA   (*(volatile uint8_t *)0xDD02u)

#define VIC_CTRL1   (*(volatile uint8_t *)0xD011u)
#define VIC_CTRL2   (*(volatile uint8_t *)0xD016u)
#define VIC_MEMPTR  (*(volatile uint8_t *)0xD018u)
#define VIC_BORDER  (*(volatile uint8_t *)0xD020u)
#define VIC_BG0     (*(volatile uint8_t *)0xD021u)

#define SCREEN_RAM  ((uint8_t *)0x4400u)
#define BITMAP_RAM  ((uint8_t *)0x6000u)

extern const uint8_t parchment_hires_bitmap[8000];
extern const uint8_t parchment_hires_screen[1000];

static void install_hires_screen(void)
{
    uint8_t old_ctrl1 = VIC_CTRL1;

    /* Pantalla apagada durante la copia para evitar basura visible. */
    VIC_CTRL1 = (uint8_t)(old_ctrl1 & 0xEFu);

    memcpy(SCREEN_RAM, parchment_hires_screen, 1000u);
    memmove(BITMAP_RAM, parchment_hires_bitmap, 8000u);

    /*
     * Banco VIC-II $4000-$7FFF.
     * Los bits de banco de CIA2 están invertidos: %10 selecciona $4000.
     */
    CIA2_DDRA |= 0x03u;
    CIA2_PRA = (uint8_t)((CIA2_PRA & 0xFCu) | 0x02u);

    /* Screen $4400 (offset $0400) y bitmap $6000 (offset $2000). */
    VIC_MEMPTR = 0x18u;

    VIC_BORDER = 2u;
    VIC_BG0 = 2u;

    /* Bitmap hires, 25 filas, pantalla visible. */
    VIC_CTRL2 &= (uint8_t)~0x10u;
    VIC_CTRL1 = (uint8_t)((old_ctrl1 | 0x20u) | 0x10u);
}

int main(void)
{
    install_hires_screen();

    for (;;) {
        /* Milestone gráfico estático. */
    }

    return 0;
}
