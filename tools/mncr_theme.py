#!/usr/bin/env python3
"""Themes: MNCR (monochrome, the default), Light, High contrast. Monochrome startup logo.
Run on the patched build tree: mncr_theme.py <tree>"""
import re
import subprocess
import sys
from pathlib import Path

APPLY = '''// MNCR: monochrome LCD look, black on muted olive, selection inverted
static void mncr_apply(void)
{
	if (ui_theme != UI_THEME_DARK || gfx_bpp() == 1) {
		gfx_knockout(false, 0, 0, 0);
		return;
	}
	const color_t ink = RGB565(16, 36, 8), lcd = RGB565(155, 188, 15);	// green liquid crystal
	ui_col.bg = ui_col.hint_bg = ui_col.strip_bg = ui_col.focus_fg = ui_col.pill_fg = lcd;
	ui_col.pill_dark_fg = lcd;	// word on the TX / RX / IDLE boxes
	ui_col.fg = ui_col.dim = ui_col.line = ui_col.tx = ui_col.rx = ui_col.warn = ink;
	ui_col.idle = ui_col.focus = ui_col.priv = ui_col.strip_warn = ui_col.chnum = ink;
	// the selection is black too, but its own value, so the drawing layer can invert what is drawn on it
	ui_col.focus = RGB565(24, 40, 8);
	gfx_knockout(true, ui_col.focus, ink, lcd);
}

'''
ACCENT = '''static void accent_apply_base(void);
static void accent_apply(void)
{
	accent_apply_base();
	mncr_apply();
}

static void accent_apply_base(void)
{'''
THEME = '''static void theme_set_base(uint8_t theme);
void ui_theme_set(uint8_t theme)
{
	// a removed theme saved in the settings becomes MNCR
	theme_set_base(theme > UI_THEME_HIGH_CONTRAST ? UI_THEME_DARK : theme);
	mncr_apply();
}

static void theme_set_base(uint8_t theme)
{'''


def main():
	tree = Path(sys.argv[1])
	files = {p: p.read_text(encoding='utf-8') for p in (tree / 'core').rglob('*.c')}
	changed = set()

	def edit(pattern, new):
		hits = [(p, m) for p, t in files.items() for m in re.finditer(pattern, t)]
		if len(hits) != 1:
			raise SystemExit('mncr_theme: found %d times: %s' % (len(hits), pattern))
		p, m = hits[0]
		files[p] = files[p][:m.start()] + new + files[p][m.end():]
		changed.add(p)

	edit(re.escape('static void accent_apply(void)\n{'), APPLY + ACCENT)
	edit(re.escape('void ui_theme_set(uint8_t theme)\n{'), THEME)
	edit(r'v_theme\[\] = \{[^;]*\};', 'v_theme[] = { UI_THEME_DARK, UI_THEME_LIGHT, UI_THEME_HIGH_CONTRAST };')
	edit(r'n_theme\[\] = \{[^;]*\};', 'n_theme[] = {\n\tTRN(SET_VALUE_THEME_MNCR, "MNCR"), TRN(SET_VALUE_THEME_WHITE, "White"),\n'
	     '\tTRN(SET_VALUE_THEME_HIGH_CONTRAST, "High contrast") };')
	# startup logo: one ink color on the theme background, no full color image
	edit(re.escape('gfx_pixel(left + x, top + y, pal[value]);'), 'gfx_pixel(left + x, top + y, ui_col.fg);')
	edit(re.escape('if (gfx_bpp() >= 4 && map && map->openfw_eeprom + COLOR_SPLASH_ADDR'),
	     'if (ui_theme != UI_THEME_DARK && gfx_bpp() >= 4 && map && map->openfw_eeprom + COLOR_SPLASH_ADDR')
	for p in changed:
		p.write_text(files[p], encoding='utf-8')
	subprocess.run([sys.executable, 'tools/i18n.py', '--sync'], cwd=tree, check=True)
	print('mncr_theme: applied')


if __name__ == '__main__':
	main()
