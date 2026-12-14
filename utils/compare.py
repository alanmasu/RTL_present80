#!/usr/bin/env python3
import argparse, difflib, html, json, re
from pathlib import Path
E=html.escape
N=r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
def read(p): return p.read_text(errors='replace') if p.is_file() else ''
def metric(files, patterns, mode='last', unit=''):
    found=[]
    for p in files:
        if not p.is_file(): continue
        for pat in patterns:
            vals=re.findall(pat,read(p),re.I|re.M)
            if vals:
                v=min(map(float,vals)) if mode=='min' else float(vals[0] if mode=='first' else vals[-1])
                return dict(v=v,unit=unit,source=p.as_uri(),status='parsed')
        found.append(p)
    return dict(v=None,unit=unit,source=found[0].as_uri() if found else '',status='unrecognized format' if found else 'missing: '+', '.join(str(p) for p in files))
def parse_sdc_clock(path):
    text=read(path)
    vals=[]
    for pat in [rf'\bset\s+CLK_PERIOD\s+({N})', rf'\bcreate_clock\b[^\n]*-period\s+({N})', rf'\b-period\s+\$?CLK_PERIOD\s+({N})']:
        vals += [float(v) for v in re.findall(pat, text, re.I)]
    return vals[0] if vals else None

def parse_innovus_targets(r):
    files=[]
    snapdirs=sorted((r/'script_snapshots').glob('innovus_*')) if (r/'script_snapshots').is_dir() else []
    for d in reversed(snapdirs):
        files += [p for p in d.glob('innovus.tcl') if p.is_file()]
    files += sorted(r.rglob('innovus.tcl'))
    for p in files:
        text=read(p)
        # floorPlan -r <aspect> <utilization> ...
        m=re.search(r'\bfloorPlan\b[^\n]*\s-r\s+\S+\s+('+N+r')\b', text, re.I)
        if m:
            return {'v':float(m.group(1))*100.0,'unit':'%','source':p.as_uri(),'status':'initial floorplan utilization from Innovus script'}
    return {'v':None,'unit':'%','source':'','status':'initial floorplan utilization not found in Innovus script'}

def find_sdcs(r):
    candidates=[]
    # Prefer the two historical snapshots used by the flow.
    for d in sorted((r/'script_snapshots').glob('*')) if (r/'script_snapshots').is_dir() else []:
        for p in d.glob('*.sdc'):
            if p.is_file(): candidates.append(p)
    for p in sorted(r.rglob('*.sdc')):
        if p not in candidates: candidates.append(p)
    return candidates

def parse_targets(r):
    sdcs=find_sdcs(r)
    clocks=[]
    for p in sdcs:
        v=parse_sdc_clock(p)
        if v is not None: clocks.append((p,v))
    # Keep distinct SDC sources; generated and input SDC are both useful.
    unique=[]
    seen=set()
    for p,v in clocks:
        key=(round(v,12),p.name)
        if key not in seen:
            unique.append((p,v)); seen.add(key)
    clock = unique[0][1] if unique else None
    if unique and any(abs(v-clock)>1e-9 for _,v in unique):
        clock_status='conflicting SDC clock periods: '+', '.join(f'{p.name}={v:g} ns' for p,v in unique)
    elif unique:
        clock_status='parsed from SDC: '+', '.join(f'{p.name}={v:g} ns' for p,v in unique)
    else:
        clock_status='clock period not found in SDC files'
    return {
        'Target clock period': {'v':clock,'unit':'ns','source':unique[0][0].as_uri() if unique else '', 'status':clock_status, 'display': ' / '.join(f'{v:g} ns' for _,v in unique) if unique else '—'},
        'Initial floorplan utilization': parse_innovus_targets(r),
    }

def collect(r,tool):
    i=tool=='Innovus'; prefix='09_postroute' if i else 'baseline'
    def f(s): return prefix+'_'+s+'.rpt'
    def m(names,patterns,mode='last',unit='',scale=1):
        files=[q for n in names for q in sorted(r.rglob(n))]
        result=metric(files or [r/'reports'/names[0]],patterns,mode,unit)
        if result['v'] is not None: result['v']*=scale
        return result
    def missing(reason): return dict(v=None,unit='',source='',status=reason)
    area_pattern=rf'^\s*\S+\s+(?:\S+\s+)?\d+\s+({N})\s*$' if i else rf'^\s*\S+\s+(?:\S+\s+)?\d+\s+({N})\s+{N}\s+{N}\s+.*$'
    slack=[rf'^\s*=?\s*Slack Time\s+({N})\s*$'] if i else [rf'^\s*Slack:=\s*({N})\s*$']
    out={'Cell area':m([f('area')],[area_pattern],'first',unit='um²'),
         'Setup slack':m([f('timing_setup' if i else 'timing')],slack,'min','ns',1 if i else .001),
         'Hold slack':m([f('timing_hold')],slack,'min','ns',1 if i else .001),
         'Total power':m([f('power')],[rf'^\s*Total Power:\s*({N})\s*$'],unit='mW')}
    if i:
        out.update({'Core area':m([f('core')],[rf'^Core area:\s*({N})\s*$'],unit='um²'),
        'Utilization':m([f('summary')],[rf'^\s*Effective Utilization:\s*({N})\s*$'],unit='%',scale=100),
        'DRC':m(['10_verifyDRC.rpt'],[r'Verification Complete\s*:\s*(\d+) Viols\.']),
        'Connectivity':m(['10_verifyLVS.rpt'],[r'Verification Complete\s*:\s*(\d+) Viols\.']),
})
    if not i:
        out.pop("Hold slack")
        files=sorted(r.rglob(f('power')))
        for p in files:
            text=read(p)
            unit=re.search(r'^\s*Power Unit:\s*(W|mW|uW|nW)\s*$',text,re.M)
            rows=re.findall(rf'^\s*Subtotal\s+{N}\s+{N}\s+{N}\s+({N})\s+{N}%\s*$',text,re.M)
            if unit and len(rows)==1:
                out['Total power']=dict(v=float(rows[0])*{'W':1000,'mW':1,'uW':.001,'nW':.000001}[unit.group(1)],unit='mW',source=p.as_uri(),status='parsed')
                break
        else:
            if files:
                out['Total power']=dict(v=None,unit='mW',source=files[0].as_uri(),status='unrecognized or ambiguous Genus power format')

    # Estimate only from same-clock, same-edge setup paths; not an SDC period.
    paths=sorted(r.rglob(f('timing_setup' if i else 'timing')))
    out['Clock period estimate']=missing('no consistent same-edge setup clock separation')
    out['Clock period estimate']['unit']='ns'
    for p in paths:
        text=read(p); vals=[]; blocks=re.split(r'^Path \d+:',text,flags=re.M)[1:]
        for block in blocks:
            if i:
                clocks=re.findall(r"(?:checked with|triggered by)\s+(leading|trailing) edge of '([^']+)'",block)
                match=re.search(rf'^\s*\+ Phase Shift\s+({N})',block,re.M)
                if len(clocks)==2 and clocks[0]==clocks[1] and match: vals.append((clocks[0][1],float(match.group(1))))
            else:
                clocks=re.findall(r'^\s*Clock:\s*\(([RF])\)\s+(\S+)',block,re.M)
                match=re.search(rf'^\s*Clock Edge:\+\s*({N})\s+({N})',block,re.M)
                if len(clocks)==2 and clocks[0]==clocks[1] and match: vals.append((clocks[0][1],(float(match.group(1))-float(match.group(2)))*.001))
        if vals and len(set(vals))==1 and vals[0][1]>0:
            out['Clock period estimate']=dict(v=vals[0][1],unit='ns',source=p.as_uri(),status='same-edge setup separation; assumes single-cycle path')
            break
    return out

def snap(r,t):
    a=sorted((r/'script_snapshots').glob(t.lower()+'_*')); return a[-1] if a else None

def diff(a,b,t):
    x,y=snap(a,t),snap(b,t)
    if not x or not y:return 'No historical script snapshots for: '+', '.join(r.name for r,z in ((a,x),(b,y)) if not z)
    out=[]
    if t=='Innovus' and (not (x/'genus_input.sdc').is_file() or not (y/'genus_input.sdc').is_file()):
        out.append(dict(name='Genus input SDC: historical snapshot unavailable',rows=[]))
    for n in sorted({p.name for p in x.iterdir() if p.is_file()}|{p.name for p in y.iterdir() if p.is_file()}):
        if n=='genus_input.sdc' and not ((x/n).is_file() and (y/n).is_file()): continue
        left,right=read(x/n).splitlines(),read(y/n).splitlines()
        if left==right: continue
        rows=[]
        for group in difflib.SequenceMatcher(None,left,right,autojunk=False).get_grouped_opcodes(3):
            if rows: rows.append(['gap',None,'',None,''])
            for tag,i,j,k,l in group:
                for z in range(max(j-i,l-k)):
                    rows.append([tag,i+z+1 if i+z<j else None,left[i+z] if i+z<j else '',k+z+1 if k+z<l else None,right[k+z] if k+z<l else ''])
        out.append(dict(name=n,rows=rows))
    return out or 'No changes'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',nargs='?',default='.');args=ap.parse_args();root=Path(args.root).resolve()
    runs=sorted([p for p in root.glob('work_*') if p.is_dir()],key=lambda p:(0,int(p.name[5:])) if p.name[5:].isdigit() else (1,p.name))
    data={r.name:{t:collect(r,t) for t in ('Innovus','Genus')} for r in runs}
    for r in runs:
        targets=parse_targets(r)
        data[r.name]['_targets']=targets
    diffs={a.name+'|'+b.name:{t:diff(a,b,t) for t in ('Innovus','Genus')} for a in runs for b in runs}
    payload=json.dumps([data,diffs]).replace('<','\\u003c')
    page='''<!doctype html><meta charset="utf-8"><title>Run comparison</title><style>body{font:15px system-ui;margin:2em}table{border-collapse:collapse;margin-bottom:2em}td,th{border:1px solid #ccc;padding:.6em;text-align:left}td.bad{background-color:#ffd9d9 !important;color:#9b1515}td.good{background-color:#daf1dc !important;color:#126329}td.unknown{background-color:#eee;color:#555}td.neutral{background-color:#edf2fa}small{display:block;color:#666}pre{white-space:pre-wrap;background:#eee;padding:1em}input{width:7em}th.best{background:#dbeafe;border:3px solid #2563eb}td.best{border-left:3px solid #2563eb;border-right:3px solid #2563eb}.diff{width:100%;table-layout:fixed;font:12px monospace}.diff td,.diff th{border:0;padding:3px 6px;vertical-align:top}.diff td{white-space:pre-wrap;overflow-wrap:anywhere}.diff col.num{width:5ch}.diff .ln{color:#777;text-align:right;background:#f3f4f6;white-space:nowrap;overflow-wrap:normal}.diff .gap{text-align:center;color:#777;background:#f3f4f6}.diff td:nth-child(3){border-left:1px solid #ccc}.diff .del{background:#ffd9d9}.diff .add{background:#daf1dc}</style><h1>Run comparison</h1><p><span style="background:#daf1dc;color:#126329;padding:6px">PASS / Improved</span> <span style="background:#ffd9d9;color:#9b1515;padding:6px">FAIL / Worse</span> <span style="background:#edf2fa;padding:6px">Neutral / No target</span> <span style="background:#eee;padding:6px">Unavailable</span></p><p>Slack deltas are omitted because constraints may differ. Slack heatmap is independent and never overrides timing failures. Heatmap compares runs within each metric (green = better, red = worse). Higher utilization and lower clock period are preferred. PASS/FAIL uses zero slack or zero violations. Clock period estimate is the reported same-edge setup separation, assuming single-cycle paths; not a measured minimum period. Timing is minimum reported path slack, not sign-off. Compare only equivalent units, views and constraints. Power in mW for supplied report format; Genus timing converted from ps to ns. Genus baseline timing summary may be from an earlier stage; path report used instead.</p><label><input id="heat" type="checkbox" style="width:auto"> Relative heatmap</label> <label><input id="slackHeat" type="checkbox" style="width:auto"> Slack heatmap (compare equivalent constraints only)</label><div id="overview"></div><h2>Pairwise comparison</h2><label>Reference <select id="a"></select></label> <label>Candidate <select id="b"></select></label><div id="pair"></div><script>const [data,diffs]=PAYLOAD; const overview=document.getElementById('overview'),pair=document.getElementById('pair'),a=document.getElementById('a'),b=document.getElementById('b'); const names=Object.keys(data), tools=['Innovus','Genus'];const heat=document.getElementById('heat');heat.onchange=()=>render();const slackHeat=document.getElementById('slackHeat');slackHeat.onchange=()=>render();const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const fmt=v=>Number(v.toPrecision(6));const timing=k=>k.endsWith('slack');const lower=k=>['Cell area','Core area','Total power','DRC','Connectivity','Clock period estimate'].includes(k);const higher=k=>timing(k)||k==='Utilization';const zero=k=>['DRC','Connectivity'].includes(k);function target(t,k){return timing(k)||zero(k)?0:null}function targetText(n,t,k){if(timing(k))return '≥ 0';if(zero(k))return '0';if(k==='Clock period estimate'){let q=data[n]._targets?.['Target clock period'];return q&&q.v!==null?fmt(q.v)+' '+q.unit:'—'}if(k==='Utilization'){let q=data[n]._targets?.['Initial floorplan utilization'];return q&&q.v!==null?fmt(q.v)+' '+q.unit+' initial':'—'}if(k==='Initial floorplan utilization')return '—';return '—'}function cell(m,t,k){if(m.v===null)return `<td class="unknown">N/A<small>${esc(m.status)}</small>${m.source?`<a href="${esc(m.source)}">report</a>`:''}</td>`;let q=target(t,k),cl=timing(k)&&m.v<0?'bad':q===null?'neutral':(timing(k)?m.v>=q:m.v<=q)?'good':'bad';return `<td class="${cl}">${fmt(m.v)} ${esc(m.unit)} ${cl==="bad"?" — FAIL":cl==="good"?" — PASS":""} <a href="${esc(m.source)}">report</a></td>`}function winners(t){const objectives=t==='Genus'?['Cell area','Total power','Clock period estimate']:['Core area','Total power','Clock period estimate','Utilization'];const checks=t==='Genus'?['Setup slack']:['Setup slack','Hold slack','DRC','Connectivity'];const eligible=names.filter(n=>objectives.every(k=>Number.isFinite(data[n][t][k]?.v))&&checks.every(k=>{const v=data[n][t][k]?.v;return Number.isFinite(v)&&(timing(k)?v>=0:v===0)}));const value=(n,k)=>data[n][t][k].v*(higher(k)?-1:1);return eligible.filter(n=>!eligible.some(o=>o!==n&&objectives.every(k=>value(o,k)<=value(n,k))&&objectives.some(k=>value(o,k)<value(n,k))))}function showDiff(d){if(typeof d==='string')return `<p>${esc(d)}</p>`;return d.map(f=>!f.rows.length?`<p>${esc(f.name)}</p>`:`<h4>${esc(f.name)}</h4><table class="diff"><colgroup><col class="num"><col><col class="num"><col></colgroup><tr><th colspan="2">${esc(a.value)}</th><th colspan="2">${esc(b.value)}</th></tr>${f.rows.map(([tag,i,x,j,y])=>tag==='gap'?`<tr><td colspan="4" class="gap">… unchanged lines omitted …</td></tr>`:`<tr><td class="ln">${i??''}</td><td class="${tag!=='equal'&&i!==null?'del':''}">${esc(x)}</td><td class="ln">${j??''}</td><td class="${tag!=='equal'&&j!==null?'add':''}">${esc(y)}</td></tr>`).join('')}</table>`).join('')}function summaryCell(m,t,k){let base=cell(m,t,k);if(!(timing(k)?slackHeat.checked:heat.checked)||m.v===null||(timing(k)&&m.v<0)||(!higher(k)&&!lower(k)))return base;let vs=names.map(n=>data[n][t][k].v).filter(v=>v!==null),lo=Math.min(...vs),hi=Math.max(...vs);if(lo===hi)return base;let score=(m.v-lo)/(hi-lo);if(lower(k))score=1-score;return base.replace('<td class="','<td style="background-color:hsl('+Math.round(score*120)+' 70% 85%) !important;color:#222" class="')}function visibleNames(t){return names.filter(n=>Object.values(data[n][t]).some(m=>m.v!==null))}function render(){if(!names.length){overview.textContent='No work_* directories found';return}overview.innerHTML=tools.map(t=>`<h2>${t}</h2>${visibleNames(t).length===names.length?'':`<p><small>Hidden (all N/A): ${names.filter(n=>!visibleNames(t).includes(n)).map(esc).join(", ")}</small></p>`}${`<p>${winners(t).length?"Best eligible (Pareto): "+winners(t).map(esc).join(", "):"No eligible run"}. Ranking: ${t==='Genus'?'minimum cell area, power and clock period estimate; setup must pass; all three objectives must be available.':'minimum core area, power and clock period estimate; maximum utilization; setup, hold and verification checks must pass; all objectives must be available.'}</p>`}<table><tr><th>Metric</th><th>Target / config</th>${visibleNames(t).map(n=>`<th class="${winners(t).includes(n)?'best':''}">${esc(n)}${winners(t).includes(n)?' ★':''}</th>`).join('')}</tr><tr><th>Target clock period</th><td class="neutral">from SDC</td>${visibleNames(t).map(n=>{let q=data[n]._targets?.['Target clock period'];let txt=q&&q.v!==null?(q.display||fmt(q.v)+' '+q.unit):'—';return `<td class="neutral${winners(t).includes(n)?' best':''}">${esc(txt)}${q?.source?` <a href="${esc(q.source)}">SDC</a>`:''}</td>`}).join('')}</tr><tr><th>Initial FP utilization</th><td class="neutral">from Innovus script</td>${visibleNames(t).map(n=>{let q=data[n]._targets?.['Initial floorplan utilization'];let txt=q&&q.v!==null?fmt(q.v)+' '+q.unit:'—';return `<td class="neutral${winners(t).includes(n)?' best':''}">${esc(txt)}${q?.source?` <a href="${esc(q.source)}">script</a>`:''}</td>`}).join('')}</tr>${Object.keys(data[names[0]][t]).filter(k=>!k.startsWith('_')).map(k=>`<tr><th>${k}</th><td class="neutral">${(()=>{let vals=[...new Set(visibleNames(t).map(n=>targetText(n,t,k)))];return vals.length===1?vals[0]:vals.filter(v=>v!=='—').join(' / ')||'—'})()}</td>${visibleNames(t).map(n=>summaryCell(data[n][t][k],t,k).replace('<td class="','<td class="'+(winners(t).includes(n)?'best ':''))).join('')}</tr>`).join('')}</table>`).join('');pair.innerHTML=tools.map(t=>`<h3>${t}</h3><table><tr><th>Metric</th><th>Reference</th><th>Candidate</th><th>Delta B-A</th><th>Delta %</th><th>Assessment</th></tr>${Object.keys(data[a.value][t]).map(k=>{let x=data[a.value][t][k],y=data[b.value][t][k],ok=x.v!==null&&y.v!==null&&x.unit===y.unit,d=ok?y.v-x.v:null;let assessment=timing(k)?(!ok?'Unknown':(x.v>=0?'PASS':'FAIL')+' → '+(y.v>=0?'PASS':'FAIL')):!ok?'Unknown':d===0?'Unchanged':higher(k)?(d>0?'Improved':'Worse'):lower(k)?(d<0?'Improved':'Worse'):'No preferred direction';let cl=assessment==='Improved'?'good':assessment==='Worse'?'bad':assessment==='Unknown'?'unknown':'neutral';return `<tr><th>${k}</th>${cell(x,t,k)}${cell(y,t,k)}<td class="${cl}">${ok&&!timing(k)?fmt(d)+(k==='Utilization'?' pp':''):'N/A'}</td><td class="${cl}">${ok&&!timing(k)&&x.v!==0?fmt(100*d/Math.abs(x.v))+'%':'N/A'}</td><td class="${cl}">${assessment}</td></tr>`}).join('')}</table><details><summary>Script diff</summary>${showDiff(diffs[a.value+'|'+b.value][t])}</details>`).join('')}for(const e of [a,b]){e.innerHTML=names.map(n=>`<option>${esc(n)}</option>`).join('');e.onchange=render}if(names.length)b.value=names.at(-1);render();</script>'''.replace('PAYLOAD',payload)
    dest=root/'scratch'/'comparrison.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(page,encoding='utf-8');print(dest)
    for n,ts in data.items():
        for t,ms in ts.items():
            if not snap(root/n,t): print(n,t,'no historical script snapshot')
            for k,m in ms.items():
                if m['v'] is None: print(n,t,k,m['status'])
if __name__=='__main__':main()
