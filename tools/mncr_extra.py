#!/usr/bin/env python3
"""Pixel (Spleen) font and a 7 second passive self test after the boot logo. mncr_extra.py <tree>"""
import sys
from pathlib import Path

SELFTEST = r'''// 7 s power-on self test. Passive only: no transmit, no audio, flash is only read.
#define ST_MS 7000u
static void st_line(int row, const char *name, const char *result)
{
	int y = 30 + row * 20;
	gfx_text(&font_8x16, 6, y, name, ui_col.fg);
	gfx_text(&font_8x16, gfx_width() - 6 - gfx_text_width(&font_8x16, result), y, result, ui_col.fg);
	gfx_flush();
}

static void ui_selftest(void)
{
	TickType_t start = xTaskGetTickCount();
	static uint8_t buf[256];
	gfx_frame_begin();
	gfx_clear(ui_col.bg);
	gfx_text(&font_8x16, 6, 6, "SELF TEST", ui_col.fg);
	gfx_fill(0, 24, gfx_width(), 2, ui_col.fg);
	st_line(0, "DISPLAY", "OK");
	// RAM: patterns in a scratch buffer
	bool ok = true;
	static const uint8_t patterns[] = { 0x00, 0xFF, 0x55, 0xAA };
	for (unsigned p = 0; p < sizeof patterns; p++) {
		volatile uint8_t *v = buf;
		for (unsigned i = 0; i < sizeof buf; i++)
			v[i] = (uint8_t)(patterns[p] ^ i);
		for (unsigned i = 0; i < sizeof buf; i++)
			ok = ok && v[i] == (uint8_t)(patterns[p] ^ i);
	}
	st_line(1, "RAM BUFFER", ok ? "OK" : "FAIL");
	uint16_t mv = board.power != NULL && board.power->battery_mv != NULL ? board.power->battery_mv() : 0;
	char volts[8] = "0.0V";
	volts[0] = (char)('0' + mv / 1000u % 10u);
	volts[2] = (char)('0' + mv / 100u % 10u);
	st_line(2, "BATTERY", mv > 6000u ? volts : mv ? "LOW" : "FAIL");
	st_line(3, "RADIO DRIVER", board.radio != NULL ? "PRESENT" : "FAIL");
	st_line(4, "GPS", board.gps == NULL ? "NONE" : "PRESENT");
	// FLASH: read as much as fits until 6.5 s
	uint32_t addr = 0, size = board.flash != NULL ? board.flash->size : 0;
	ok = size != 0;
	while (ok && addr + sizeof buf <= size && xTaskGetTickCount() - start < pdMS_TO_TICKS(ST_MS - 500u)) {
		storage_lock();
		ok = board.flash->read(addr, buf, sizeof buf);
		storage_unlock();
		addr += sizeof buf;
		if ((addr & 0xFFFFu) == 0)
			vTaskDelay(1);
	}
	char kb[16];
	sbuf_t b;
	sb_init(&b, kb, sizeof kb);
	sb_u32(&b, addr / 1024u, 1);
	sb_str(&b, " KB OK");
	st_line(5, "FLASH READ", ok ? kb : "FAIL");
	st_line(7, "RF TX / AUDIO", "NOT TESTED");
	TickType_t used = xTaskGetTickCount() - start;
	if (used < pdMS_TO_TICKS(ST_MS))
		vTaskDelay(pdMS_TO_TICKS(ST_MS) - used);
}

static void ui_task(void *arg)
{'''


def edit(path, old, new):
	text = path.read_text(encoding='utf-8')
	if text.count(old) != 1:
		raise SystemExit('mncr_extra: anchor not found once: ' + old)
	path.write_text(text.replace(old, new), encoding='utf-8')


def main():
	ui = Path(sys.argv[1]) / 'core/ui'
	# pixel fonts, as on a tactical radio LCD
	edit(Path(sys.argv[1]) / 'boards/dm32/config.mk', 'CONFIG_FONT_AA ?= y', 'CONFIG_FONT_AA ?= n')
	edit(ui / 'ui.c', 'static void ui_task(void *arg)\n{', SELFTEST)
	# after the logo, whose duration is a setting
	edit(ui / 'ui.c', '\t\thold -= slice;\n\t}', '\t\thold -= slice;\n\t}\n\tif (have_fb)\n\t\tui_selftest();')
	edit(ui / 'ui.c', '#include "config.h"',
	     '#include "config.h"\n#include "font.h"\n#include "gfx.h"\n#include "fmt.h"\n#include "storage/storage.h"')
	print('mncr_extra: applied')


if __name__ == '__main__':
	main()
