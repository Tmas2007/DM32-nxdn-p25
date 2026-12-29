#!/usr/bin/env python3
"""Adds an 8.33 kHz step to Tools > Frequency Scan. Run on the patched build tree: monitor833.py <tree>"""
import sys
from pathlib import Path

HELPER = '''// distance from hz up to the next scan point; 8333 means the exact 25/3 kHz grid from the lower limit
static uint32_t monitor_bump(const struct mc_cfg *cfg, uint32_t hz)
{
	uint32_t off = hz - cfg->lo;
	if (cfg->step != 8333u) {
		uint32_t rem = off % cfg->step;
		return rem ? cfg->step - rem : 0;
	}
	uint64_t n = (uint64_t)off * 3u / 25000u;
	while ((n * 25000u + 1u) / 3u < off)
		n++;
	return (uint32_t)((n * 25000u + 1u) / 3u - off);
}

'''
FIRST = 'static uint32_t monitor_first(const struct mc_cfg *cfg, uint32_t from)\n{'
EDITS = [
	(FIRST, HELPER + FIRST),
	('uint32_t rem = (lo - cfg->lo) % cfg->step;\n\t\tuint32_t bump = rem ? cfg->step - rem : 0;',
	 'uint32_t bump = monitor_bump(cfg, lo);'),
	('monitor_steps[] = { 6250, 12500,', 'monitor_steps[] = { 6250, 8333, 12500,'),
	('monitor_step = 1, monitor_filter', 'monitor_step = 2, monitor_filter'),
	('if (monitor_step < 2)\n\t\t\tsb_str(&b, monitor_step == 0 ? ".25" : ".5");',
	 'if (monitor_steps[monitor_step] % 1000u)\n\t\t\tsb_str(&b, monitor_steps[monitor_step] == 6250 ? ".25" :\n'
	 '\t\t\t\t       monitor_steps[monitor_step] == 8333 ? ".33" : ".5");'),
]


def main():
	files = {p: p.read_text(encoding='utf-8') for p in (Path(sys.argv[1]) / 'core').rglob('*.c')}
	changed = set()
	for old, new in EDITS:
		hits = [p for p, t in files.items() if old in t]
		if len(hits) != 1 or files[hits[0]].count(old) != 1:
			raise SystemExit('monitor833: anchor not found once: ' + old)
		files[hits[0]] = files[hits[0]].replace(old, new)
		changed.add(hits[0])
	for p in changed:
		p.write_text(files[p], encoding='utf-8')
	print('monitor833: applied')


if __name__ == '__main__':
	main()
