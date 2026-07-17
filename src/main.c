#include <conio.h>
#include <stdint.h>

#define CIA1_PORT_A (*(volatile uint8_t *)0xDC00u)
#define VIC_BORDER  (*(volatile uint8_t *)0xD020u)
#define VIC_RASTER  (*(volatile uint8_t *)0xD012u)

#define ABADIA_JOY_UP     0x01u
#define ABADIA_JOY_DOWN   0x02u
#define ABADIA_JOY_LEFT   0x04u
#define ABADIA_JOY_RIGHT  0x08u
#define ABADIA_JOY_FIRE   0x10u

static void wait_frame(void)
{
    while (VIC_RASTER != 250u) {
    }

    while (VIC_RASTER == 250u) {
    }
}

int main(void)
{
    uint8_t x = 20u;
    uint8_t y = 15u;
    uint8_t joystick;

    bgcolor(COLOR_BLACK);
    bordercolor(COLOR_BLACK);
    textcolor(COLOR_LIGHTBLUE);
    clrscr();

    gotoxy(8u, 3u);
    cputs("ABADIA C64 - ENTORNO OK");

    gotoxy(5u, 5u);
    cputs("JOYSTICK EN PUERTO 2 PARA MOVER");

    gotoxy(7u, 7u);
    cputs("FIRE CAMBIA EL COLOR DEL BORDE");

    for (;;) {
        gotoxy(x, y);
        cputc(32);

        joystick = (uint8_t)(~CIA1_PORT_A);

        if ((joystick & ABADIA_JOY_UP) != 0u && y > 10u) {
            --y;
        }

        if ((joystick & ABADIA_JOY_DOWN) != 0u && y < 23u) {
            ++y;
        }

        if ((joystick & ABADIA_JOY_LEFT) != 0u && x > 0u) {
            --x;
        }

        if ((joystick & ABADIA_JOY_RIGHT) != 0u && x < 39u) {
            ++x;
        }

        if ((joystick & ABADIA_JOY_FIRE) != 0u) {
            VIC_BORDER = COLOR_RED;
        } else {
            VIC_BORDER = COLOR_BLACK;
        }

        gotoxy(x, y);
        cputc(64);

        wait_frame();
    }
}
