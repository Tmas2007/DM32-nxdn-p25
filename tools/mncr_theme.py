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
	const color_t ink = RGB565(16, 24, 8), lcd = RGB565(142, 172, 72);	// PRC-148 style backlit LCD
	ui_col.bg = ui_col.hint_bg = ui_col.strip_bg = ui_col.focus_fg = ui_col.pill_fg = lcd;
	ui_col.pill_dark_fg = lcd;	// word on the TX / RX / IDLE boxes
	ui_col.fg = ui_col.dim = ui_col.line = ui_col.tx = ui_col.rx = ui_col.warn = ink;
	ui_col.idle = ui_col.focus = ui_col.priv = ui_col.strip_warn = ui_col.chnum = ink;
	// the selection is black too, but its own value, so the drawing layer can invert what is drawn on it
	ui_col.focus = RGB565(24, 28, 8);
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
	# the logo keeps its four shades (ink to LCD green); one with a light background is flipped
	edit(re.escape('gfx_clear(ui_col.bg);\n\tfor (int y = 0; y < edge; y++) {'),
	     'gfx_clear(ui_col.bg);\n\tunsigned flip = ui_theme == UI_THEME_DARK && ((uint8_t)ui_render_scratch[0] >> 6) == 3 ? 3u : 0u;\n'
	     '\tfor (int y = 0; y < edge; y++) {')
	# the 128 px logo is scaled up with smoothing instead of repeating pixels
	edit(r'unsigned col = \(unsigned\)x \* SPLASH_EDGE / \(unsigned\)edge;\s*uint8_t packed = [^\n]*\n\s*unsigned value = [^\n]*;',
	     'unsigned fx = (unsigned)x * (SPLASH_EDGE - 1u) * 256u / (unsigned)(edge - 1);\n'
	     '\t\t\tunsigned fy = (unsigned)y * (SPLASH_EDGE - 1u) * 256u / (unsigned)(edge - 1);\n'
	     '\t\t\tunsigned sum = 0;\n\t\t\t(void)row;\n'
	     '\t\t\tfor (unsigned k = 0; k < 4; k++) {\n'
	     '\t\t\t\tunsigned c = fx / 256u + (k & 1u), r = fy / 256u + (k >> 1);\n'
	     '\t\t\t\tunsigned wx = k & 1u ? fx % 256u : 256u - fx % 256u, wy = k >> 1 ? fy % 256u : 256u - fy % 256u;\n'
	     '\t\t\t\tif (c >= SPLASH_EDGE)\n\t\t\t\t\tc = SPLASH_EDGE - 1u;\n'
	     '\t\t\t\tif (r >= SPLASH_EDGE)\n\t\t\t\t\tr = SPLASH_EDGE - 1u;\n'
	     '\t\t\t\tuint8_t p = (uint8_t)ui_render_scratch[(r * SPLASH_EDGE + c) / 4u];\n'
	     '\t\t\t\tsum += (((p >> (6u - 2u * (c % 4u))) & 3u) ^ flip) * wx * wy;\n'
	     '\t\t\t}\n\t\t\tunsigned value = (sum + 32768u) >> 16;')
	edit(re.escape('if (gfx_bpp() >= 4 && map && map->openfw_eeprom + COLOR_SPLASH_ADDR'),
	     'if (ui_theme != UI_THEME_DARK && gfx_bpp() >= 4 && map && map->openfw_eeprom + COLOR_SPLASH_ADDR')
	for p in changed:
		p.write_text(files[p], encoding='utf-8')
	subprocess.run([sys.executable, 'tools/i18n.py', '--sync'], cwd=tree, check=True)
	print('mncr_theme: applied')


if __name__ == '__main__':
	main()
