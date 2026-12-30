#!/usr/bin/env python3
"""Hooks the MNCR scripts into tools/build_current.py, after the last patch and before the compile."""
from pathlib import Path

SCRIPTS = ('mncr_theme.py', 'monitor833.py', 'mncr_extra.py', 'mncr_ui.py', 'mncr_logo.py')
ANCHOR = "\tversion = out('git', 'rev-parse', '--short=8', 'HEAD', cwd=ROOT)\n"

path = Path(__file__).with_name('build_current.py')
lines = path.read_text(encoding='utf-8').replace('\r\n', '\n').split('\n')
# drop hooks an earlier upload put in the wrong place
drop = SCRIPTS + ('prc152_theme.py',)
text = '\n'.join(l for l in lines if not any('tools/' + s in l for s in drop))
if text.count(ANCHOR) != 1:
	raise SystemExit('add_mncr: anchor not found in build_current.py')
hooks = ''.join("\trun('python3', ROOT / 'tools/%s', tree)\n" % s for s in SCRIPTS)
path.write_text(text.replace(ANCHOR, hooks + ANCHOR), encoding='utf-8')
print('add_mncr: hooked')
