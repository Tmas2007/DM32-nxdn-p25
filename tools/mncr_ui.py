#!/usr/bin/env python3
"""Square corners, inverted drawing on the selection, continuous RSSI and volume bars. mncr_ui.py <tree>"""
import re
import subprocess
import sys
from pathlib import Path

KNOCK = '''// MNCR: ink drawn inside a selection bar turns into the LCD color
static color_t ko_key, ko_ink, ko_to, ko_grid;
static struct { int16_t x0, y0, x1, y1; } ko_box[8];
static uint8_t ko_next;

void gfx_knockout(bool on, color_t key, color_t ink, color_t to, color_t grid)
{
	ko_grid = grid;
	ko_on = on;
	ko_key = key;
	ko_ink = ink;
	ko_to = to;
}

static color_t ko(int x, int y, color_t c)
{
	if (ko_on && (c == ko_ink || c == ko_key))
		for (int i = 0; i < 8; i++)
			if (x >= ko_box[i].x0 && x < ko_box[i].x1 && y >= ko_box[i].y0 && y < ko_box[i].y1)
				return ko_to;
	return c;
}

static void ko_fill(int x0, int y0, int x1, int y1, color_t c)
{
	// a background fill removes the boxes it covers; a selection fill adds one
	if (c == ko_to)
		for (int i = 0; i < 8; i++)
			if (x0 <= ko_box[i].x0 && x1 >= ko_box[i].x1 && y0 <= ko_box[i].y0 && y1 >= ko_box[i].y1)
				ko_box[i].x1 = 0;
	if (c == ko_key && x1 - x0 > 16 && y1 - y0 > 6) {
		ko_box[ko_next].x0 = (int16_t)x0;
		ko_box[ko_next].y0 = (int16_t)y0;
		ko_box[ko_next].x1 = (int16_t)x1;
		ko_box[ko_next].y1 = (int16_t)y1;
		ko_next = (uint8_t)((ko_next + 1) % 8);
	}
}

void gfx_fill(int x, int y, int w, int h, color_t c)
{'''


def edit(path, old, new):
	text = path.read_text(encoding='utf-8')
	if text.count(old) != 1:
		raise SystemExit('mncr_ui: anchor not found once: ' + old)
	path.write_text(text.replace(old, new), encoding='utf-8')


def main():
	ui = Path(sys.argv[1]) / 'core/ui'
	gfx = ui / 'gfx.c'
	edit(gfx, 'void gfx_fill(int x, int y, int w, int h, color_t c)\n{', KNOCK)
	edit(gfx, 'static void edge_pixel(int x, int y, color_t fg, unsigned a)\n{\n',
	     'static bool ko_on;\t// MNCR theme active\nstatic void edge_pixel(int x, int y, color_t fg, unsigned a)\n{\n'
	     '\tif (ko_on) {\n\t\tif (a < 2)\n\t\t\treturn;\n\t\ta = 1;\n\t}\n')
	edit(gfx, 'for (int yy = y0; yy < y1; yy++)\n\t\tif (x0 < x1)\n\t\t\tspan(x0, x1, yy, c);\n}\n\nvoid gfx_pixel',
	     'if (ko_on) {\n\t\tko_fill(x0, y0, x1, y1, c);\n\t\tif (c == ko_ink)\n\t\t\tc = ko(x0, y0, c);\n\t}\n'
	     '\tfor (int yy = y0; yy < y1; yy++)\n\t\tif (x0 < x1) {\n\t\t\tbool lcd = ko_on && c == ko_to;\t// the dark gaps between LCD dots\n'
	     '\t\t\tspan(x0, x1, yy, c);\n'
	     '\t\t\tif (lcd && ko_grid != ko_to && yy % 3 != 2)\n\t\t\t\tfor (int xx = x0 + (2 - x0 % 3 + 3) % 3; xx < x1; xx += 3)\n'
	     '\t\t\t\t\tspan(xx, xx + 1, yy, ko_grid);\n\t\t}\n}\n\nvoid gfx_pixel')
	edit(gfx, 'span(x, x + 1, y, c);\n}\n\ncolor_t gfx_get_pixel', 'span(x, x + 1, y, ko(x, y, c));\n}\n\ncolor_t gfx_get_pixel')
	edit(gfx, 'void gfx_clear(color_t c)\n{', 'void gfx_clear(color_t c)\n{\n\tfor (int i = 0; i < 8; i++)\n\t\tko_box[i].x1 = 0;\n\tif (ko_on && c == ko_to) {\n'
	     '\t\tgfx_fill(0, 0, gfx_width(), gfx_height(), c);\n\t\treturn;\n\t}')
	edit(gfx, 'return text(f, x, y, s, fg, false, 0);', 'return text(f, x, y, s, ko(x + ox + 1, y + oy + f->h / 2, fg), false, 0);')
	# square corners everywhere
	edit(gfx, 'gfx_fill(x + 1, y, w - 2, h, c);\n\tgfx_vline(x, y + 1, h - 2, c);\n\tgfx_vline(x + w - 1, y + 1, h - 2, c);',
	     'gfx_fill(x, y, w, h, c);')
	edit(ui / 'gfx.h', 'void gfx_clear(color_t c);', 'void gfx_clear(color_t c);\nvoid gfx_knockout(bool on, color_t key, color_t ink, color_t to, color_t grid);')
	screens = ui / 'ui_screens.c'
	edit(screens, 'ui_colors_t ui_col;', 'ui_colors_t ui_col;\nstatic void draw_meter(int x, int y, int w, int h, int16_t dbm);')
	# no signal meter in the status line, no IDLE box, no icons before menu items
	edit(screens, 'rx -= sw + f->w / 2;\n', 'rx -= sw + f->w / 2;\n\t\tif (ui_theme == UI_THEME_DARK) {\n\t\t\trx += sw + f->w / 2;\n\t\t} else\n')
	edit(screens, 'pbg = ui_col.warn; pfg = colored_pill_fg(); break;\n\tdefault: break;\n\t}\n',
	     'pbg = ui_col.warn; pfg = colored_pill_fg(); break;\n\tdefault: break;\n\t}\n'
	     '\tif (ui_theme == UI_THEME_DARK && st == RS_IDLE && !scan_pill) {\n\t\tword = "";\n\t\tpbg = pfg = ui_col.bg;\n\t}\n')
	edit(screens, 'x = factory_hub_icon(', 'x = ui_theme == UI_THEME_DARK ? x : factory_hub_icon(')
	# no accent colors and no colored (pink, bubble) styles
	menus = ui / 'ui_menus.c'
	t = menus.read_text(encoding='utf-8')
	def block(start, end, new):
		nonlocal t
		a = t.index(start)
		b = t.index(end, a)
		t = t[:a] + new + t[b:]
	block('static const int16_t v_style[]', '_Static_assert(sizeof v_style',
	      'static const int16_t v_style[] = { UI_STYLE_RADIOFOUNDRY, UI_STYLE_CENTERED, UI_STYLE_FACTORY,\n'
	      '\tUI_STYLE_FACTORY_CENTERED };\nstatic const tr_id_t n_style[] = { TRX(SET_VALUE_STYLE_CLASSIC, "RadioFoundry"),\n'
	      '\tTRN(SET_VALUE_STYLE_CENTERED, "Centered Home"), TRX(SET_VALUE_STYLE_FACTORY, "Factory Classic"),\n'
	      '\tTRX(SET_VALUE_STYLE_FACTORY_CENTERED, "Factory Centered") };\n')
	a = t.index('static const int16_t v_accent[]')
	b = t.index('};', t.index('n_accent[]', a)) + 2
	t = t[:a] + ('static const int16_t v_accent[] = { UI_ACCENT_DEFAULT };\n'
		     'static const tr_id_t n_accent[] = { TRN(VALUE_DEFAULT, "Default") };') + t[b:]
	# no Theme row in Settings
	row = 'LIST(TRN(SET_LABEL_THEME, "Theme"), "contrast night green", UI_SET_THEME, v_theme, n_theme),'
	if t.count(row) != 1:
		raise SystemExit('mncr_ui: Theme row not found')
	t = t.replace(row, '')
	for name in ('int16_t v_theme[]', 'tr_id_t n_theme[]'):
		t = t.replace('static const ' + name, 'static const __attribute__((unused)) ' + name)
	# menu rows the MNCR build does not offer
	for row in (r'\tLIST\(TRN\(SET_LABEL_HIGHLIGHT_COLOR,[^\n]*\n', r'\tTOGGLE\(TRN\(SET_LABEL_FILLED_STATUS_BAR,[^\n]*\n',
		    r'\tTOGGLE\(TRN\(SET_LABEL_LARGE_TEXT,[^\n]*\n', r'\tLIST\(TRN\(SET_LABEL_VISUAL_STYLE,[^\n]*\n\t\tv_style, n_style\),\n',
		    r'\tLIST\(TRN\(SET_LABEL_HOME_TEXT_COLOR,[^\n]*\n'):
		t, n = re.subn(row, '', t)
		if n != 1:
			raise SystemExit('mncr_ui: menu row found %d times: %s' % (n, row))
	for name in ('v_style[]', 'n_style[]', 'v_accent[]', 'n_accent[]'):
		t = t.replace(name + ' =', name + ' __attribute__((unused)) =')
	menus.write_text(t, encoding='utf-8')
	# the hidden settings stay at their defaults whatever was saved
	app = ui / 'ui_app.c'
	edit(app, 'ui_st.large_text = v != 0; break;', 'ui_st.large_text = false; break;')
	edit(app, 'ui_st.home_text_color = v >= 0 && v < UI_ACCENT_COUNT ? (uint8_t)v : 0; break;', 'ui_st.home_text_color = 0; break;')
	# the visual style is always Factory Classic
	edit(app, 'ui_visual_style_set((uint8_t)ui_svc_setting_get(UI_SET_CLASSIC_STYLE));', 'ui_visual_style_set(UI_STYLE_FACTORY);')
	edit(app, 'case UI_SET_CLASSIC_STYLE:\n\t\tui_visual_style_set((uint8_t)v);', 'case UI_SET_CLASSIC_STYLE:\n\t\tui_visual_style_set(UI_STYLE_FACTORY);')
	# only the selected (or receiving) pane has a filled A / B tag
	edit(screens, 'gfx_fill(0, y, sm->w + 4, sm->h, sel || rx ? c : ui_col.line);',
	     'gfx_fill(0, y, sm->w + 4, sm->h, sel || rx ? c : ui_theme == UI_THEME_DARK ? ui_col.bg : ui_col.line);')
	# dual watch: a number key types into the VFO, switching to its side first when the other one is selected
	dual = ui / 'ui_dual.c'
	dual.write_text(dual.read_text(encoding='utf-8') + '\n#if CONFIG_DUAL_WATCH\n'
			'// the pane holding a VFO, the selected one first; -1 when neither does\n'
			'int mncr_dual_vfo_pane(void)\n{\n\tint sel = dual()->sel;\n'
			'\tif (ref[sel].vfo)\n\t\treturn sel;\n\treturn ref[!sel].vfo ? !sel : -1;\n}\n#endif\n', encoding='utf-8')
	edit(app, '} else {\n\t\t\tchar q[2] = { (char)(\'0\' + d), 0 };',
	     '#if CONFIG_DUAL_WATCH\n\t\t} else if (ui_st.dual.on) {\n\t\t\tint p = mncr_dual_vfo_pane();\n'
	     '\t\t\tif (p < 0) {\n\t\t\t\tui_toast("No VFO in dual watch");\n\t\t\t} else {\n'
	     '\t\t\t\tui_dual_select((uint8_t)p);\n\t\t\t\tentry_last = now;\n\t\t\t\tentry_digit((char)(\'0\' + d));\n\t\t\t}\n'
	     '#endif\n\t\t} else {\n\t\t\tchar q[2] = { (char)(\'0\' + d), 0 };')
	# the typed digits stay while the radio is still moving over to the VFO
	edit(app, 'if (ui_st.entry && (now - entry_last >= ENTRY_TIMEOUT_MS || !view->vfo))',
	     'bool on_vfo = view->vfo;\n#if CONFIG_DUAL_WATCH\n'
	     '\ton_vfo = on_vfo || (ui_st.dual.on && mncr_dual_vfo_pane() == ui_st.dual.sel);\n#endif\n'
	     '\tif (ui_st.entry && (now - entry_last >= ENTRY_TIMEOUT_MS || !on_vfo))')
	edit(app, 'static void entry_digit(char d)\n{', '#if CONFIG_DUAL_WATCH\nint mncr_dual_vfo_pane(void);\n#endif\n\nstatic void entry_digit(char d)\n{')
	# dot-matrix characters in the MNCR theme
	GLYPH = "// MNCR: tactical LCD style 5x7 dot-matrix characters, scaled to each font's cell\nstatic const uint8_t mncr_font[94][5] = {\n\t{ 0x00, 0x00, 0x5F, 0x00, 0x00 },\n\t{ 0x00, 0x07, 0x00, 0x07, 0x00 },\n\t{ 0x14, 0x7F, 0x14, 0x7F, 0x14 },\n\t{ 0x24, 0x2A, 0x7F, 0x2A, 0x12 },\n\t{ 0x23, 0x13, 0x08, 0x64, 0x62 },\n\t{ 0x36, 0x49, 0x55, 0x22, 0x50 },\n\t{ 0x00, 0x05, 0x03, 0x00, 0x00 },\n\t{ 0x00, 0x1C, 0x22, 0x41, 0x00 },\n\t{ 0x00, 0x41, 0x22, 0x1C, 0x00 },\n\t{ 0x14, 0x08, 0x3E, 0x08, 0x14 },\n\t{ 0x08, 0x08, 0x3E, 0x08, 0x08 },\n\t{ 0x00, 0x50, 0x30, 0x00, 0x00 },\n\t{ 0x08, 0x08, 0x08, 0x08, 0x08 },\n\t{ 0x00, 0x60, 0x60, 0x00, 0x00 },\n\t{ 0x20, 0x10, 0x08, 0x04, 0x02 },\n\t{ 0x3E, 0x51, 0x49, 0x45, 0x3E },\n\t{ 0x00, 0x42, 0x7F, 0x40, 0x00 },\n\t{ 0x42, 0x61, 0x51, 0x49, 0x46 },\n\t{ 0x21, 0x41, 0x45, 0x4B, 0x31 },\n\t{ 0x18, 0x14, 0x12, 0x7F, 0x10 },\n\t{ 0x27, 0x45, 0x45, 0x45, 0x39 },\n\t{ 0x3C, 0x4A, 0x49, 0x49, 0x30 },\n\t{ 0x01, 0x71, 0x09, 0x05, 0x03 },\n\t{ 0x36, 0x49, 0x49, 0x49, 0x36 },\n\t{ 0x06, 0x49, 0x49, 0x29, 0x1E },\n\t{ 0x00, 0x36, 0x36, 0x00, 0x00 },\n\t{ 0x00, 0x56, 0x36, 0x00, 0x00 },\n\t{ 0x08, 0x14, 0x22, 0x41, 0x00 },\n\t{ 0x14, 0x14, 0x14, 0x14, 0x14 },\n\t{ 0x00, 0x41, 0x22, 0x14, 0x08 },\n\t{ 0x02, 0x01, 0x51, 0x09, 0x06 },\n\t{ 0x32, 0x49, 0x79, 0x41, 0x3E },\n\t{ 0x7E, 0x11, 0x11, 0x11, 0x7E },\n\t{ 0x7F, 0x49, 0x49, 0x49, 0x36 },\n\t{ 0x3E, 0x41, 0x41, 0x41, 0x22 },\n\t{ 0x7F, 0x41, 0x41, 0x22, 0x1C },\n\t{ 0x7F, 0x49, 0x49, 0x49, 0x41 },\n\t{ 0x7F, 0x09, 0x09, 0x09, 0x01 },\n\t{ 0x3E, 0x41, 0x49, 0x49, 0x7A },\n\t{ 0x7F, 0x08, 0x08, 0x08, 0x7F },\n\t{ 0x00, 0x41, 0x7F, 0x41, 0x00 },\n\t{ 0x20, 0x40, 0x41, 0x3F, 0x01 },\n\t{ 0x7F, 0x08, 0x14, 0x22, 0x41 },\n\t{ 0x7F, 0x40, 0x40, 0x40, 0x40 },\n\t{ 0x7F, 0x02, 0x0C, 0x02, 0x7F },\n\t{ 0x7F, 0x04, 0x08, 0x10, 0x7F },\n\t{ 0x3E, 0x41, 0x41, 0x41, 0x3E },\n\t{ 0x7F, 0x09, 0x09, 0x09, 0x06 },\n\t{ 0x3E, 0x41, 0x51, 0x21, 0x5E },\n\t{ 0x7F, 0x09, 0x19, 0x29, 0x46 },\n\t{ 0x46, 0x49, 0x49, 0x49, 0x31 },\n\t{ 0x01, 0x01, 0x7F, 0x01, 0x01 },\n\t{ 0x3F, 0x40, 0x40, 0x40, 0x3F },\n\t{ 0x1F, 0x20, 0x40, 0x20, 0x1F },\n\t{ 0x3F, 0x40, 0x38, 0x40, 0x3F },\n\t{ 0x63, 0x14, 0x08, 0x14, 0x63 },\n\t{ 0x07, 0x08, 0x70, 0x08, 0x07 },\n\t{ 0x61, 0x51, 0x49, 0x45, 0x43 },\n\t{ 0x00, 0x7F, 0x41, 0x41, 0x00 },\n\t{ 0x02, 0x04, 0x08, 0x10, 0x20 },\n\t{ 0x00, 0x41, 0x41, 0x7F, 0x00 },\n\t{ 0x04, 0x02, 0x01, 0x02, 0x04 },\n\t{ 0x40, 0x40, 0x40, 0x40, 0x40 },\n\t{ 0x00, 0x01, 0x02, 0x04, 0x00 },\n\t{ 0x20, 0x54, 0x54, 0x54, 0x78 },\n\t{ 0x7F, 0x48, 0x44, 0x44, 0x38 },\n\t{ 0x38, 0x44, 0x44, 0x44, 0x20 },\n\t{ 0x38, 0x44, 0x44, 0x48, 0x7F },\n\t{ 0x38, 0x54, 0x54, 0x54, 0x18 },\n\t{ 0x08, 0x7E, 0x09, 0x01, 0x02 },\n\t{ 0x0C, 0x52, 0x52, 0x52, 0x3E },\n\t{ 0x7F, 0x08, 0x04, 0x04, 0x78 },\n\t{ 0x00, 0x44, 0x7D, 0x40, 0x00 },\n\t{ 0x20, 0x40, 0x44, 0x3D, 0x00 },\n\t{ 0x7F, 0x10, 0x28, 0x44, 0x00 },\n\t{ 0x00, 0x41, 0x7F, 0x40, 0x00 },\n\t{ 0x7C, 0x04, 0x18, 0x04, 0x78 },\n\t{ 0x7C, 0x08, 0x04, 0x04, 0x78 },\n\t{ 0x38, 0x44, 0x44, 0x44, 0x38 },\n\t{ 0x7C, 0x14, 0x14, 0x14, 0x08 },\n\t{ 0x08, 0x14, 0x14, 0x18, 0x7C },\n\t{ 0x7C, 0x08, 0x04, 0x04, 0x08 },\n\t{ 0x48, 0x54, 0x54, 0x54, 0x20 },\n\t{ 0x04, 0x3F, 0x44, 0x40, 0x20 },\n\t{ 0x3C, 0x40, 0x40, 0x20, 0x7C },\n\t{ 0x1C, 0x20, 0x40, 0x20, 0x1C },\n\t{ 0x3C, 0x40, 0x30, 0x40, 0x3C },\n\t{ 0x44, 0x28, 0x10, 0x28, 0x44 },\n\t{ 0x0C, 0x50, 0x50, 0x50, 0x3C },\n\t{ 0x44, 0x64, 0x54, 0x4C, 0x44 },\n\t{ 0x00, 0x08, 0x36, 0x41, 0x00 },\n\t{ 0x00, 0x00, 0x7F, 0x00, 0x00 },\n\t{ 0x00, 0x41, 0x36, 0x08, 0x00 },\n\t{ 0x10, 0x08, 0x08, 0x10, 0x08 },\n};\n\nstatic bool mncr_glyph(const font_t *f, int x, int y, uint8_t c, color_t fg)\n{\n\tif (c < 33u || c > 126u || f->h < 9 || f->w < 6)\n\t\treturn false;\n\tif (c >= \'a\' && c <= \'z\')\n\t\tc = (uint8_t)(c - 32);\t// capitals only, as on the tactical LCD\n\tint sy = (f->h - 2) / 7, top = y + (f->h - 7 * sy) / 2;\n\tfor (int i = 0; i < 5; i++) {\n\t\tint p = (f->w - 1) / 5;\t// one column's width, the same for all five\n\t\tint x0 = x + (f->w - 5 * p - (p == 1)) / 2 + i * p;\n\t\tfor (int r = 0; r < 7; r++)\n\t\t\tif (mncr_font[c - 33u][i] & 1u << r)\n\t\t\t\tgfx_fill(x0, top + r * sy,\n\t\t\t\t\t p + (p > 1 || (i < 4 && mncr_font[c - 33u][i + 1] & 1u << r) ||\n\t\t\t\t\t\t     (i < 3 && mncr_font[c - 33u][i + 2] & 1u << r) ? 0 : 1),\n\t\t\t\t\t sy, fg);\n\t}\n\treturn true;\n}\n\n"
	edit(gfx, 'static int text(const font_t *f, int x, int y, const char *s, color_t fg, bool opaque, color_t bg)\n{',
	     GLYPH + 'static int text(const font_t *f, int x, int y, const char *s, color_t fg, bool opaque, color_t bg)\n{')
	edit(gfx, '\t\tif (g != NULL) {\n\t\t\tint bytes = cp > 0xFF',
	     '\t\tif (ko_on && cp <= 0xFF && mncr_glyph(f, x, y, (uint8_t)cp, fg))\n\t\t\tg = NULL;\n\t\tif (g != NULL) {\n\t\t\tint bytes = cp > 0xFF')
	edit(gfx, 'font_glyph(f, (uint8_t)*s, &top, &rows, glyph_scratch);\n\t\tif (g == NULL) {',
	     'font_glyph(f, (uint8_t)*s, &top, &rows, glyph_scratch);\n\t\tif (ko_on && mncr_glyph(f, x, y, (uint8_t)*s, fg))\n\t\t\tcontinue;\n\t\tif (g == NULL) {')
	# no numbers before the menu rows; the number keys still open them
	edit(screens, '\t\tif (it.num) {\n\t\t\tchar n[3]', '\t\tif (it.num && ui_theme != UI_THEME_DARK) {\n\t\t\tchar n[3]')
	# the Zones menu is called NET PRESETS
	hits = 0
	for p in (Path(sys.argv[1]) / 'core').rglob('*.c'):
		t = p.read_text(encoding='utf-8')
		if 'TITLE_ZONES, "Zones"' in t:
			hits += t.count('TITLE_ZONES, "Zones"')
			p.write_text(t.replace('TITLE_ZONES, "Zones"', 'TITLE_ZONES, "NET PRESETS"'), encoding='utf-8')
	if not hits:
		raise SystemExit('mncr_ui: the Zones label was not found')
	subprocess.run([sys.executable, 'tools/i18n.py', '--sync'], cwd=Path(sys.argv[1]), check=True)
	# main menu order: Settings, Net presets, Net, Tools, Recent, Messages, Contacts (then Last caller)
	edit(menus, 'return (uint8_t)(hub_has_last() ? i : i + 1u);',
	     'static const uint8_t order[] = { 7, 4, 5, 6, 3, 2, 1, 0 };\n\treturn order[i < 8u ? i : 7u];')
	# the step next to the width, on single and dual watch
	edit(ui / 'ui_screens.h', 'extern ui_colors_t ui_col;', 'extern ui_colors_t ui_col;\nconst char *mncr_step_text(uint32_t hz);')
	edit(screens, 'ui_colors_t ui_col;\n', 'ui_colors_t ui_col;\n\n'
	     '// "8.33kHz", "12.5kHz", "25kHz"\nconst char *mncr_step_text(uint32_t hz)\n{\n\tstatic char t[14];\n'
	     '\tunsigned k = (unsigned)(hz / 1000u), d = (unsigned)(hz % 1000u / 10u), n = 0;\n'
	     '\tif (k >= 100u)\n\t\tt[n++] = (char)(\'0\' + k / 100u % 10u);\n\tif (k >= 10u)\n\t\tt[n++] = (char)(\'0\' + k / 10u % 10u);\n'
	     '\tt[n++] = (char)(\'0\' + k % 10u);\n\tif (d) {\n\t\tt[n++] = \'.\';\n\t\tt[n++] = (char)(\'0\' + d / 10u);\n'
	     '\t\tif (d % 10u)\n\t\t\tt[n++] = (char)(\'0\' + d % 10u);\n\t}\n\tt[n++] = \'k\';\n\tt[n++] = \'H\';\n\tt[n++] = \'z\';\n\tt[n] = 0;\n\treturn t;\n}\n')
	edit(screens, 'bw_temp ? ui_col.warn : ui_col.fg) + f->w;\n',
	     'bw_temp ? ui_col.warn : ui_col.fg) + f->w;\n\tx = gfx_text(f, x, y, mncr_step_text(v->vfo_step_hz), ui_col.fg) + f->w;\n')
	edit(screens, 'sb_str(&b, v->ch.bw == RADIO_BW_25K ? "25k" : "12.5k");\n            sb_str(&b, "  TX ");',
	     'sb_str(&b, v->ch.bw == RADIO_BW_25K ? "25k" : "12.5k");\n            sb_chr(&b, \' \');\n            sb_str(&b, mncr_step_text(v->vfo_step_hz));\n            sb_str(&b, "  TX ");')
	text = dual.read_text(encoding='utf-8')
	old = 'sb_str(&b, ch.bw == RADIO_BW_25K ? " 25k" : " 12.5k");'
	if text.count(old) != 2:
		raise SystemExit('mncr_ui: dual width lines not found')
	dual.write_text(text.replace(old, old + ' sb_str(&b, " "); sb_str(&b, mncr_step_text(ui_view()->vfo_step_hz));'), encoding='utf-8')
	# Channels is NET, and every "zone" on screen reads NET
	def words(m):
		return m.group(1) + re.sub(r'\b[Zz][Oo][Nn][Ee][Ss]?\b', 'NET', m.group(2)) + '"'
	core = Path(sys.argv[1]) / 'core'
	for p in list(core.rglob('*.c')) + list(core.rglob('*.h')):
		t = p.read_text(encoding='utf-8')
		new = re.sub(r'(\bTR[XN]?\(\s*[A-Z0-9_]+\s*,\s*")((?:[^"\\]|\\.)*)"', words, t)
		new = new.replace('TITLE_CHANNELS, "Channels"', 'TITLE_CHANNELS, "NET"')
		if new != t:
			p.write_text(new, encoding='utf-8')
	subprocess.run([sys.executable, 'tools/i18n.py', '--sync'], cwd=Path(sys.argv[1]), check=True)
	# no "Step" label in the VFO's top corner: the step already stands next to the width
	edit(screens, '\t\tint rw = gfx_text_width(L->small, right);',
	     '\t\tif (v->vfo && ui_theme == UI_THEME_DARK)\n\t\t\tright[0] = 0;\n\t\tint rw = gfx_text_width(L->small, right);')
	# PROGRAMMING... while a PC reads or writes the codeplug
	port = ui.parent / 'cps/cps_port.c'
	edit(port, 'static void handler(const uint8_t *buf, size_t len, uint32_t now_ms)\n{\n',
	     'volatile uint32_t mncr_cps_rx;\t// counts bytes-from-the-PC calls, for the PROGRAMMING screen\n\n'
	     'static void handler(const uint8_t *buf, size_t len, uint32_t now_ms)\n{\n\tmncr_cps_rx++;\n')
	edit(ui / 'ui.c', 'static void ui_task(void *arg)\n{', 'extern volatile uint32_t mncr_cps_rx;\n\n'
	     'static void ui_programming(void)\n{\n\tstatic const char title[] = "PROGRAMMING...";\n\tconst font_t *f = &font_12x24;\n'
	     '\tgfx_frame_begin();\n\tgfx_clear(ui_col.bg);\n'
	     '\tgfx_text(f, (gfx_width() - gfx_text_width(f, title)) / 2, (gfx_height() - f->h) / 2, title, ui_col.fg);\n'
	     '\tgfx_flush();\n}\n\nstatic void ui_task(void *arg)\n{')
	edit(ui / 'ui.c', '\tfor (;;) {\n', '\tuint32_t cps_seen = mncr_cps_rx;\n\tTickType_t cps_at = 0;\n\tbool cps_screen = false;\n\tfor (;;) {\n'
	     '\t\tif (have_fb && mncr_cps_rx != cps_seen) {\t// stays 3 s after the last data\n'
	     '\t\t\tcps_seen = mncr_cps_rx;\n\t\t\tcps_at = xTaskGetTickCount();\n'
	     '\t\t\tif (!cps_screen) {\n\t\t\t\tcps_screen = true;\n\t\t\t\tset_backlight(ui_app_brightness());\n\t\t\t\tui_programming();\n\t\t\t}\n\t\t}\n'
	     '\t\tif (cps_screen) {\n\t\t\tif (xTaskGetTickCount() - cps_at < pdMS_TO_TICKS(3000)) {\n'
	     '\t\t\t\tinput_event_t drop;\n\t\t\t\twhile (input_next(&drop, 0))\n\t\t\t\t\t;\n'
	     '\t\t\t\tvTaskDelay(pdMS_TO_TICKS(50));\n\t\t\t\tcontinue;\n\t\t\t}\n'
	     '\t\t\tcps_screen = false;\n\t\t\tradio_get_view(&view);\n\t\t\tgfx_frame_begin();\n\t\t\tui_app_draw();\n\t\t\tgfx_flush();\n\t\t}\n')
	# the MNCR drawing and screens need more UI stack (the stack check found 88 bytes short at 504 words)
	edit(ui / 'ui.c', 'void ui_start(void)\n{',
	     '#if UI_TASK_STACK_WORDS < 600\n#undef UI_TASK_STACK_WORDS\n#define UI_TASK_STACK_WORDS 600\n#endif\n\nvoid ui_start(void)\n{')
	# dual watch: both frequencies in the same large digits
	edit(screens, 'int next = sel && !entry ? factory_frequency(', 'int next = (sel || ui_theme == UI_THEME_DARK) && !entry ? factory_frequency(')
	# keep the sky plot clear of the title above it
	edit(ui / 'ui_gps.c', 'static void draw_sky(const ui_position_t *p, int y)\n{\n',
	     'static void draw_sky(const ui_position_t *p, int y)\n{\n\ty += ui_layout.small->h;\n')
	# at flush, a selection bar is carried on over any background columns left at the right edge (a scroll bar gutter)
	edit(gfx, 'void gfx_flush(void)\n{\n\tif (display == NULL)\n\t\treturn;\n',
	     'void gfx_flush(void)\n{\n\tif (display == NULL)\n\t\treturn;\n'
	     '\tfor (int i = 0; ko_on && i < 8; i++) {\n'
	     '\t\tif (ko_box[i].x1 - ko_box[i].x0 <= gfx_width() / 2)\n\t\t\tcontinue;\n'
	     '\t\tfor (int x = gfx_width() - 1; x >= gfx_width() - 16; x--) {\n'
	     '\t\t\tint y = ko_box[i].y0;\n'
	     '\t\t\twhile (y < ko_box[i].y1 && gfx_get_pixel(x, y) == ko_to)\n\t\t\t\ty++;\n'
	     '\t\t\tif (y == ko_box[i].y1)\n'
	     '\t\t\t\tfor (y = ko_box[i].y0; y < ko_box[i].y1; y++)\n\t\t\t\t\tspan(x, x + 1, y, ko_key);\n'
	     '\t\t}\n\t}\n')
	# no filled status strip in MNCR
	edit(screens, 'ui_theme != UI_THEME_BLACK_ORANGE;', 'ui_theme != UI_THEME_BLACK_ORANGE && ui_theme != UI_THEME_DARK;')
	edit(screens, 'static void draw_meter(int x, int y, int w, int h, int16_t dbm)\n{',
	     'static void draw_meter(int x, int y, int w, int h, int16_t dbm)\n{\n'
	     '\tif (ui_theme == UI_THEME_DARK) {\t// one continuous bar\n'
	     '\t\tint v = dbm == 0 || dbm <= -120 ? 0 : dbm >= -60 ? 60 : dbm + 120;\n'
	     '\t\ty -= 2;\n\t\th += 5;\n\t\tgfx_rect(x, y, w, h, ui_col.fg);\n\t\tgfx_fill(x + 2, y + 2, (w - 4) * v / 60, h - 4, ui_col.fg);\n\t\treturn;\n\t}')
	edit(screens, 'static void volume_segments(int x, int y, int w, int h, int step)\n{',
	     'static void volume_segments(int x, int y, int w, int h, int step)\n{\n'
	     '\tif (ui_theme == UI_THEME_DARK) {\n\t\tgfx_rect(x, y, w, h, ui_col.fg);\n'
	     '\t\tgfx_fill(x + 2, y + 2, (w - 4) * step / RADIO_VOLUME_MAX, h - 4, ui_col.fg);\n\t\treturn;\n\t}')
	print('mncr_ui: applied')


if __name__ == '__main__':
	main()
