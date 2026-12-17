#pragma once
/*
 * Bounds for the YUNZII raw-HID screen path.
 * Host-compilable: this header includes only the C standard library.
 * Command 0x0A is the vendor module-firmware bridge and is rejected.
 * Screen commands 0x40, 0x41, 0x42 and 0x81 stay, with a clamped payload.
 */
#include <stdbool.h>
#include <stdint.h>

#define YUNZII_HID_MAX 64
#define YUNZII_SCREEN_OFFSET 7
#define YUNZII_SCREEN_MAX_PAYLOAD 57

typedef enum {
    YUNZII_HID_REJECT = 0,
    YUNZII_HID_SCREEN = 1,
    YUNZII_HID_PASSTHROUGH_FORBIDDEN = 2,
    YUNZII_HID_OTHER = 3
} yunzii_hid_class_t;

static inline yunzii_hid_class_t yunzii_classify_hid(const uint8_t *data, uint8_t length) {
    if (data == 0 || length < 1 || length > YUNZII_HID_MAX) {
        return YUNZII_HID_REJECT;
    }
    if (data[0] == 0x0A) {
        return YUNZII_HID_PASSTHROUGH_FORBIDDEN;
    }
    if (data[0] == 0x40 || data[0] == 0x41 || data[0] == 0x42 || data[0] == 0x81) {
        return YUNZII_HID_SCREEN;
    }
    return YUNZII_HID_OTHER;
}

/* reported is the length byte from the host. packet_len is the HID buffer length. */
static inline bool yunzii_screen_payload_len(uint8_t reported, uint8_t packet_len, uint8_t *out) {
    uint8_t room;
    if (out == 0 || packet_len < (YUNZII_SCREEN_OFFSET + 1) || packet_len > YUNZII_HID_MAX) {
        return false;
    }
    room = (uint8_t)(packet_len - YUNZII_SCREEN_OFFSET);
    if (room > YUNZII_SCREEN_MAX_PAYLOAD) {
        room = YUNZII_SCREEN_MAX_PAYLOAD;
    }
    *out = reported > room ? room : reported;
    return true;
}
