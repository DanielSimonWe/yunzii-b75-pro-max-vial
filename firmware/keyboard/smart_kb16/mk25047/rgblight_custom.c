#include "quantum.h"

#ifdef RGBLIGHT_ENABLE

rgb_led_t led[RGBLIGHT_LED_COUNT];

static void rgblight_custom_init(void) {}

static void rgblight_custom_set_color(int index, uint8_t red, uint8_t green, uint8_t blue) {
    if (index < 0 || index >= RGBLIGHT_LED_COUNT) {
        return;
    }

    led[index].r = red;
    led[index].g = green;
    led[index].b = blue;
}

static void rgblight_custom_set_color_all(uint8_t red, uint8_t green, uint8_t blue) {
    for (uint8_t i = 0; i < RGBLIGHT_LED_COUNT; i++) {
        rgblight_custom_set_color(i, red, green, blue);
    }
}

static void rgblight_custom_flush(void) {
    // The vendor firmware mirrors this buffer into RGB Matrix during matrix flush.
}

const rgblight_driver_t rgblight_driver = {
    .init          = rgblight_custom_init,
    .set_color     = rgblight_custom_set_color,
    .set_color_all = rgblight_custom_set_color_all,
    .flush         = rgblight_custom_flush,
};

#endif  // RGBLIGHT_ENABLE
