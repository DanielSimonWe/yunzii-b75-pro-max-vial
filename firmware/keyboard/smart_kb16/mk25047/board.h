#pragma once

#include_next <board.h>

/*
 * The Maple bootloader on this keyboard reads the factory flash-size register
 * at 0x1FFFF7E0. DFU upload from 0x08002000 returned 122880 bytes and then
 * stalled, so that register reads 128 KB. STM32F103xB matches that density
 * and the linker script. The previous STM32F103xE override does not.
 */