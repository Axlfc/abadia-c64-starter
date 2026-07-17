#include <stdint.h>
#include <string.h>

#define CIA2_PRA   (*(volatile uint8_t *)0xDD00u)
#define CIA2_DDRA  (*(volatile uint8_t *)0xDD02u)

#define VIC_CTRL1  (*(volatile uint8_t *)0xD011u)
#define VIC_CTRL2  (*(volatile uint8_t *)0xD016u)
#define VIC_MEMPTR (*(volatile uint8_t *)0xD018u)
#define VIC_BORDER (*(volatile uint8_t *)0xD020u)
#define VIC_BG0    (*(volatile uint8_t *)0xD021u)

#define SCREEN_RAM ((uint8_t *)0x0400u)
#define BITMAP_RAM ((uint8_t *)0x2000u)
#define COLOR_RAM  ((uint8_t *)0xD800u)

extern const uint8_t parchment_bitmap[8000];
extern const uint8_t parchment_screen[1000];
extern const uint8_t parchment_color[1000];

static void install_parchment(void)
{
    uint8_t old_ctrl1 = VIC_CTRL1;

    /* Apaga momentáneamente la pantalla mientras copiamos. */
    VIC_CTRL1 = (uint8_t)(old_ctrl1 & 0xEFu);

    /*
     * Copiar primero screen/color. Después memmove permite que el bitmap
     * incrustado se desplace con seguridad aunque origen y destino solapen.
     */
    memcpy(SCREEN_RAM, parchment_screen, 1000u);
    memcpy(COLOR_RAM, parchment_color, 1000u);
    memmove(BITMAP_RAM, parchment_bitmap, 8000u);

    /* VIC bank 0: $0000-$3FFF. */
    CIA2_DDRA |= 0x03u;
    CIA2_PRA = (uint8_t)((CIA2_PRA & 0xFCu) | 0x03u);

    VIC_BORDER = 0u;
    VIC_BG0 = 0u;

    /* Screen $0400 + bitmap $2000. */
    VIC_MEMPTR = 0x18u;

    /* Bitmap mode + 25 filas. */
    VIC_CTRL1 = (uint8_t)((old_ctrl1 | 0x20u) | 0x10u);

    /* Multicolor bitmap. */
    VIC_CTRL2 |= 0x10u;
}

int main(void)
{
    install_parchment();

    for (;;) {
    }
}
