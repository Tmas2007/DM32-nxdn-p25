#!/usr/bin/env python3
"""Pixel (Spleen) font and a 7 second passive self test after the boot logo. mncr_extra.py <tree>"""
import sys
from pathlib import Path

SELFTEST = r'''// 7 s power-on self test. Passive only: no transmit, no audio, flash is only read.
#define ST_MS 7000u
static void ui_selftest(void)
{
	TickType_t start = xTaskGetTickCount();
	static uint8_t buf[256];
	static const char title[] = "SELF TEST...";
	const font_t *f = &font_12x24;
	gfx_frame_begin();
	gfx_clear(ui_col.bg);
	gfx_text(f, (gfx_width() - gfx_text_width(f, title)) / 2, (gfx_height() - f->h) / 2, title, ui_col.fg);
	gfx_flush();
	// silent checks: RAM patterns, battery reading, then flash reads for the rest of the time
	for (unsigned p = 0; p < 4; p++)
		for (unsigned i = 0; i < sizeof buf; i++)
			((volatile uint8_t *)buf)[i] = (uint8_t)((p * 0x55u) ^ i);
	if (board.power != NULL && board.power->battery_mv != NULL)
		(void)board.power->battery_mv();
	uint32_t addr = 0, size = board.flash != NULL ? board.flash->size : 0;
	bool ok = size != 0;
	while (ok && addr + sizeof buf <= size && xTaskGetTickCount() - start < pdMS_TO_TICKS(ST_MS - 500u)) {
		storage_lock();
		ok = board.flash->read(addr, buf, sizeof buf);
		storage_unlock();
		addr += sizeof buf;
		if ((addr & 0x3FFFu) == 0)
			vTaskDelay(1);
	}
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
