#!/usr/bin/env python3
"""Generate a local HTML comparison. Python standard library only."""
import argparse
import difflib
import html
import re
from pathlib import Path

E = html.escape
NUM = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'

def read(p):
    return p.read_text(errors='replace') if p.is_file() else ''

def extract(p, pattern):
    matches = re.findall(pattern, read(p), re.I | re.M)
    return matches[-1] if matches else None

def cell(p, pattern, timing=False):
    v = extract(p, pattern)
    if v is None:
        return '<td class="unknown">N/A</td>'
    cls = ('bad' if float(v) < 0 else 'good') if timing else ''
    return f'<td class="{cls}">{E(v)} <a href="{E(p.resolve().as_uri())}">report</a></td>'

def slack(p):
    # Only explicitly labelled slack values, not arrival/required times.
    values = re.findall(r'^\s*slack(?:\s*\([^)]*\))?\s*[:=]?\s*('+NUM+r')\s*$', read(p), re.I|re.M)
    if not values:
        return '<td class="unknown">N/A</td>'
    v = min(map(float, values))
    return f'<td class="{"bad" if v<0 else "good"}">{v:g} <a href="{E(p.resolve().as_uri())}">report</a></td>'

def check(p, pattern):
    v = extract(p, pattern)
    if v is None:
        return '<td class="unknown">N/A'+(f' <a href="{E(p.resolve().as_uri())}">report</a>' if p.is_file() else '')+'</td>'
    return f'<td class="{"good" if int(v)==0 else "bad"}">{E(v)} <a href="{E(p.resolve().as_uri())}">report</a></td>'

def snapshot(run, tool):
    dirs = sorted((run/'script_snapshots').glob(tool+'_*'))
    return dirs[-1] if dirs else None, len(dirs)

def diff(a,b,tool):
    x,n = snapshot(a,tool); y,m = snapshot(b,tool)
    if not x or not y: return '<p>Snapshot unavailable.</p>'
    out=[]
    for name in sorted({p.name for p in x.iterdir() if p.is_file()} | {p.name for p in y.iterdir() if p.is_file()}):
        out.extend(difflib.unified_diff(read(x/name).splitlines(),read(y/name).splitlines(),fromfile=a.name+'/'+name,tofile=b.name+'/'+name,lineterm=''))
    return f'<p>Latest snapshots ({n}, {m} recorded). Earlier snapshots remain on disk.</p><pre>{E(chr(10).join(out) or "No changes")}</pre>'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('root',nargs='?',default='.'); args=ap.parse_args()
    root=Path(args.root).resolve(); runs=sorted((p for p in root.glob('work_*') if p.is_dir()),key=lambda p:(0,int(p.name[5:])) if p.name[5:].isdigit() else (1,p.name))
    parts=['<!doctype html><meta charset="utf-8"><title>Run comparison</title><style>body{font:15px system-ui;margin:2em}table{border-collapse:collapse}td,th{padding:.6em;border:1px solid #ccc;text-align:left}.bad{background:#ffd9d9}.good{background:#daf1dc}.unknown{color:#777}pre{overflow:auto;background:#eee;padding:1em}a{font-size:.8em}</style><h1>Run comparison</h1><p>Red: negative reported slack or nonzero violations. Green: nonnegative reported slack or zero violations. N/A: missing or unrecognized data. Timing refers only to reported paths; not sign-off. Values retain report units.</p>']
    for tool in ('innovus','genus'):
        parts.append(f'<h2>{tool.title()}</h2><table><tr><th>Run</th><th>Cell area</th><th>Setup slack</th><th>Hold slack</th><th>Power total</th>'+('<th>Core area</th><th>DRC count</th><th>Connectivity errors</th><th>LVS</th>' if tool=='innovus' else '')+'</tr>')
        for r in runs:
            p=r/'reports'; prefix='09_postroute' if tool=='innovus' else 'baseline'
            area=cell(p/(prefix+'_area.rpt'),r'^\s*(?:Total cell area|Cell area)\s*[:=]\s*('+NUM+r')\s*$')
            setup=slack(p/(prefix+('_timing_setup.rpt' if tool=='innovus' else '_timing.rpt')))
            hold=slack(p/(prefix+'_timing_hold.rpt'))
            power=cell(p/(prefix+'_power.rpt'),r'^\s*Total power\s*[:=]\s*('+NUM+r')\s*(?:[munp]?W)?\s*$')
            # Power units are not normalized; link raw report.
            if tool=='innovus':
                extra=cell(p/(prefix+'_core.rpt'),r'^Core area:\s*('+NUM+r')\s*$')+check(p/'10_verifyDRC.rpt',r'^\s*Total (?:DRC )?violations\s*[:=]\s*(\d+)\s*$')+check(p/'10_verifyLVS.rpt',r'^\s*Total (?:connectivity )?errors\s*[:=]\s*(\d+)\s*$')+'<td class="unknown">Not run</td>'
            else: extra=''
            parts.append('<tr><th>'+E(r.name)+'</th>'+area+setup+hold+power+extra+'</tr>')
        parts.append('</table>')
    parts.append('<h2>Script differences (consecutive runs)</h2>')
    for a,b in zip(runs,runs[1:]):
        parts.append(f'<details><summary>{E(a.name)} → {E(b.name)}</summary>')
        for tool in ('genus','innovus'): parts.append(f'<h3>{tool}</h3>'+diff(a,b,tool))
        parts.append('</details>')
    parts.append('<h2>Raw reports</h2>')
    for r in runs:
        parts.append(f'<details><summary>{E(r.name)}</summary>')
        for p in sorted((r/'reports').glob('*.rpt')):
            if p.is_file(): parts.append(f'<div><a href="{E(p.resolve().as_uri())}">{E(p.name)}</a></div>')
        parts.append('</details>')
    dest=root/'scratch/comparison.html'; dest.write_text('\n'.join(parts),encoding='utf-8'); print(dest)
if __name__=='__main__': main()
