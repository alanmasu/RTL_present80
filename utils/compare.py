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

def sdc_clock_ns(path):
    """Clock period in ns, honouring `set_units -time 1000ps` style headers."""
    v=parse_sdc_clock(path)
    if v is None: return None
    u=re.search(r'^\s*set_units\b[^\n]*-time\s+(\d*\.?\d*)\s*(ps|ns|us)\b',read(path),re.M|re.I)
    return v*(float(u.group(1) or 1)*{'ps':1e-3,'ns':1.0,'us':1e3}[u.group(2).lower()] if u else 1.0)

def snap_files(r,tool,pattern):
    d=snap(r,tool)
    return sorted(d.glob(pattern)) if d else []

def clock_target(r,tool):
    """Genus: the SDC Genus read (copied into its last snapshot). Innovus: the SDC Genus wrote.
    No fallback: if the SDC is missing or has no clock, the target is N/A."""
    if tool=='Genus':
        files,where=snap_files(r,'Genus','*.sdc'),'Genus input SDC (last snapshot)'
    else:
        files,where=(sorted((r/'outputs').glob('*_synth.sdc')) if (r/'outputs').is_dir() else []),'Genus output SDC'
    for p in files:
        v=sdc_clock_ns(p)
        if v is not None:
            return dict(v=v,unit='ns',source=p.as_uri(),status=f'{where}: {p.name}',display=f'{v:g} ns',warn=False)
    status=f'no clock period in {where}' if files else f'{where} not found'
    return dict(v=None,unit='ns',source=files[0].as_uri() if files else '',status=status,display=None,warn=False)

# Active (non-comment) floorplan command in a script; Stylus or legacy syntax.
FP_CMD=re.compile(r'^\s*(floorPlan|create_floorplan)\b(.*)$',re.M)
def floorplan_targets(r):
    """Aspect ratio and initial utilization from the floorplan command in the last Innovus
    script snapshot. Logs are not read: no snapshot or no -r/-core_density_size -> N/A."""
    def na(unit,status,src=''): return dict(v=None,unit=unit,source=src,status=status,display=None,warn=False)
    scripts=snap_files(r,'Innovus','innovus*.tcl')
    if not scripts:
        return na('%','no Innovus script snapshot'),na('','no Innovus script snapshot')
    for p in scripts:
        for cmd,args in FP_CMD.findall(read(p)):
            src,how=p.as_uri(),f'{p.parent.name}/{p.name}: {cmd}{args}'.strip()[:200]
            m=re.search(rf'(?:\s-r|-core_density_size)\s+\{{?\s*({N})\s+({N})',args)
            if m:
                a,u=float(m.group(1)),float(m.group(2))*100
                return (dict(v=u,unit='%',source=src,status=how,display=f'{u:g} %',warn=False),
                        dict(v=a,unit='',source=src,status=how,display=f'{a:g}',warn=False))
            return na('%','floorplan has no target utilization: '+how,src),na('','floorplan has no target aspect ratio: '+how,src)
    return na('%','no floorplan command in script snapshot',scripts[0].as_uri()),na('','no floorplan command in script snapshot',scripts[0].as_uri())

def sessions(r,tool):
    """How many times the tool was started in this run dir (snapshots, else log files).
    Reports keep only the last session, so >1 is flagged."""
    d=r/'script_snapshots'
    n=len(list(d.glob(tool.lower()+'_*'))) if d.is_dir() else 0
    how='script snapshots'
    if not n:
        stem=tool.lower()+'.log'
        n=len([p for p in r.glob(stem+'*') if re.fullmatch(re.escape(stem)+r'\d*',p.name)]); how='log files'
    if not n: return dict(v=None,unit='',source='',status='no sessions found',display=None,warn=False)
    return dict(v=n,unit='',source='',status=f'{n} {tool} sessions ({how}); reports are from the last one only' if n>1 else f'1 session ({how})',display=str(n),warn=n>1)

def parse_targets(r):
    util,aspect=floorplan_targets(r)
    return {'Genus':{'Target clock period':clock_target(r,'Genus'),'Sessions':sessions(r,'Genus')},
            'Innovus':{'Target clock period':clock_target(r,'Innovus'),'Initial floorplan utilization':util,'Target aspect ratio':aspect,'Sessions':sessions(r,'Innovus')}}

def read_note(r):
    for n in ('note.md','note.txt','notes.md','notes.txt'):
        p=r/n
        if p.is_file(): return dict(text=read(p).strip(),source=p.as_uri(),name=n)
    return None

def core_aspect(r,name):
    """Core height / width from the doCoreReport output (same convention as floorPlan -r)."""
    p=r/'reports'/name
    if not p.is_file(): return dict(v=None,unit='',source='',status='missing: '+str(p))
    m=re.search(rf'^Core W x H:\s*({N})\s*x\s*({N})\s*$',read(p),re.M)
    if not m or float(m.group(1))==0: return dict(v=None,unit='',source=p.as_uri(),status='unrecognized format')
    return dict(v=float(m.group(2))/float(m.group(1)),unit='',source=p.as_uri(),status='parsed')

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
        'Aspect ratio':core_aspect(r,f('core')),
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
    runs=sorted([p for p in root.glob('work_*') if p.is_dir()],key=lambda p:(0,int(p.name[5:]),'') if p.name[5:].isdigit() else (2,0,p.name) if p.name=='work_live' else (1,0,p.name))  # unsaved work_live always last
    data={r.name:{t:collect(r,t) for t in ('Innovus','Genus')} for r in runs}
    for r in runs:
        targets=parse_targets(r)
        data[r.name]['_targets']=targets
        data[r.name]['_note']=read_note(r)
    diffs={a.name+'|'+b.name:{t:diff(a,b,t) for t in ('Innovus','Genus')} for a in runs for b in runs}
    payload=json.dumps([data,diffs]).replace('<','\\u003c')
    page='''<!doctype html><meta charset="utf-8"><title>Run comparison</title><style>body{font:15px system-ui;margin:2em}table{border-collapse:collapse;margin-bottom:2em}td,th{border:1px solid #ccc;padding:.6em;text-align:left}td.bad{background-color:#ffd9d9 !important;color:#9b1515}td.good{background-color:#daf1dc !important;color:#126329}td.unknown{background-color:#eee;color:#555}td.neutral{background-color:#edf2fa}small{display:block;color:#666}pre{white-space:pre-wrap;background:#eee;padding:1em}input{width:7em}th.best{background:#dbeafe;border:3px solid #2563eb}td.best{border-left:3px solid #2563eb;border-right:3px solid #2563eb}.diff{width:100%;table-layout:fixed;font:12px monospace}.diff td,.diff th{border:0;padding:3px 6px;vertical-align:top}.diff td{white-space:pre-wrap;overflow-wrap:anywhere}.diff col.num{width:5ch}.diff .ln{color:#777;text-align:right;background:#f3f4f6;white-space:nowrap;overflow-wrap:normal}.diff .gap{text-align:center;color:#777;background:#f3f4f6}.diff td:nth-child(3){border-left:1px solid #ccc}.diff .del{background:#ffd9d9}.diff .add{background:#daf1dc}tr.sep>th,tr.sep>td{border-bottom:4px solid #444 !important}td.warn{background-color:#fff4d6;color:#7a5200}td.note{vertical-align:top;font-size:13px;max-width:28em}td.note.empty{color:#999}.notebox{max-height:10em;overflow:auto;white-space:pre-wrap}</style><h1>Run comparison</h1><p><span style="background:#daf1dc;color:#126329;padding:6px">PASS / Improved</span> <span style="background:#ffd9d9;color:#9b1515;padding:6px">FAIL / Worse</span> <span style="background:#edf2fa;padding:6px">Neutral / No target</span> <span style="background:#eee;padding:6px">Unavailable</span></p><p>Slack deltas are omitted because constraints may differ. Slack heatmap is independent and never overrides timing failures. Heatmap compares runs within each metric (green = better, red = worse). Higher utilization and lower clock period are preferred. PASS/FAIL uses zero slack or zero violations. Clock period estimate is the reported same-edge setup separation, assuming single-cycle paths; not a measured minimum period. Timing is minimum reported path slack, not sign-off. Compare only equivalent units, views and constraints. Power in mW for supplied report format; Genus timing converted from ps to ns. Genus baseline timing summary may be from an earlier stage; path report used instead.</p><label><input id="heat" type="checkbox" style="width:auto"> Relative heatmap</label> <label><input id="slackHeat" type="checkbox" style="width:auto"> Slack heatmap (compare equivalent constraints only)</label><div id="overview"></div><h2>Pairwise comparison</h2><label>Reference <select id="a"></select></label> <label>Candidate <select id="b"></select></label><div id="pair"></div><script>const [data,diffs]=PAYLOAD;const tg=(n,t,k)=>data[n]._targets?.[t]?.[k];const tgText=q=>q?(q.display??(q.v!==null?fmt(q.v)+' '+q.unit:'N/A')):'N/A';function noteHtml(n){let o=data[n]._note;return o?`<div class="notebox">${esc(o.text)}</div><small><a href="${esc(o.source)}">${esc(o.name)}</a></small>`:'—'}function noteRow(t){return `<tr><th>Notes</th>${visibleNames(t).map(n=>`<td class="note${data[n]._note?'':' empty'}${winners(t).includes(n)?' best':''}">${noteHtml(n)}</td>`).join('')}</tr>`}function targetRows(t){const rows=[['Target clock period','Target clock period','SDC']];if(t==='Innovus')rows.push(['Initial floorplan utilization','Initial FP utilization','script'],['Target aspect ratio','Target aspect ratio','script']);rows.push(['Sessions','Sessions in run dir','']);return rows.map(([k,label,lnk],idx)=>`<tr${idx===rows.length-1?' class="sep"':''}><th>${label}</th>${visibleNames(t).map(n=>{let q=tg(n,t,k);return `<td class="${q?.v==null&&!q?.display?'unknown':q?.warn?'warn':'neutral'}${winners(t).includes(n)?' best':''}" title="${esc(q?.status??'')}">${esc(tgText(q))}${q?.source&&lnk?` <a href="${esc(q.source)}">${lnk}</a>`:''}${k!=='Sessions'&&(q?.warn||(q?.v==null&&!q?.display))?`<small>${esc(q?.status??'')}</small>`:''}</td>`}).join('')}</tr>`).join('')}function pairTargets(t){const ks=Object.keys(data[a.value]._targets?.[t]??{});return ks.map((k,idx)=>{let x=tg(a.value,t,k),y=tg(b.value,t,k),ok=x?.v!=null&&y?.v!=null,d=ok?y.v-x.v:null;const c=q=>q?.v==null&&!q?.display?'unknown':'neutral',cl=ok?'neutral':'unknown';return `<tr${idx===ks.length-1?' class="sep"':''}><th>${k}</th><td class="${c(x)}">${esc(tgText(x))}</td><td class="${c(y)}">${esc(tgText(y))}</td><td class="${cl}">${ok?fmt(d):'N/A'}</td><td class="${cl}">${ok&&x.v?fmt(100*d/Math.abs(x.v))+'%':'N/A'}</td><td class="${cl}">${!ok?'Unknown':d===0?'Same':'Changed'}</td></tr>`}).join('')} const overview=document.getElementById('overview'),pair=document.getElementById('pair'),a=document.getElementById('a'),b=document.getElementById('b'); const names=Object.keys(data), tools=['Innovus','Genus'];const heat=document.getElementById('heat');heat.onchange=()=>render();const slackHeat=document.getElementById('slackHeat');slackHeat.onchange=()=>render();const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const fmt=v=>Number(v.toPrecision(6));const timing=k=>k.endsWith('slack');const lower=k=>['Cell area','Core area','Total power','DRC','Connectivity','Clock period estimate'].includes(k);const higher=k=>timing(k)||k==='Utilization';const zero=k=>['DRC','Connectivity'].includes(k);function target(t,k){return timing(k)||zero(k)?0:null}function cell(m,t,k){if(m.v===null)return `<td class="unknown">N/A<small>${esc(m.status)}</small>${m.source?`<a href="${esc(m.source)}">report</a>`:''}</td>`;let q=target(t,k),cl=timing(k)&&m.v<0?'bad':q===null?'neutral':(timing(k)?m.v>=q:m.v<=q)?'good':'bad';return `<td class="${cl}">${fmt(m.v)} ${esc(m.unit)} ${cl==="bad"?" — FAIL":cl==="good"?" — PASS":""} <a href="${esc(m.source)}">report</a></td>`}function winners(t){const objectives=t==='Genus'?['Cell area','Total power','Clock period estimate']:['Core area','Total power','Clock period estimate','Utilization'];const checks=t==='Genus'?['Setup slack']:['Setup slack','Hold slack','DRC','Connectivity'];const eligible=names.filter(n=>objectives.every(k=>Number.isFinite(data[n][t][k]?.v))&&checks.every(k=>{const v=data[n][t][k]?.v;return Number.isFinite(v)&&(timing(k)?v>=0:v===0)}));const value=(n,k)=>data[n][t][k].v*(higher(k)?-1:1);return eligible.filter(n=>!eligible.some(o=>o!==n&&objectives.every(k=>value(o,k)<=value(n,k))&&objectives.some(k=>value(o,k)<value(n,k))))}function showDiff(d){if(typeof d==='string')return `<p>${esc(d)}</p>`;return d.map(f=>!f.rows.length?`<p>${esc(f.name)}</p>`:`<h4>${esc(f.name)}</h4><table class="diff"><colgroup><col class="num"><col><col class="num"><col></colgroup><tr><th colspan="2">${esc(a.value)}</th><th colspan="2">${esc(b.value)}</th></tr>${f.rows.map(([tag,i,x,j,y])=>tag==='gap'?`<tr><td colspan="4" class="gap">… unchanged lines omitted …</td></tr>`:`<tr><td class="ln">${i??''}</td><td class="${tag!=='equal'&&i!==null?'del':''}">${esc(x)}</td><td class="ln">${j??''}</td><td class="${tag!=='equal'&&j!==null?'add':''}">${esc(y)}</td></tr>`).join('')}</table>`).join('')}function summaryCell(m,t,k){let base=cell(m,t,k);if(!(timing(k)?slackHeat.checked:heat.checked)||m.v===null||(timing(k)&&m.v<0)||(!higher(k)&&!lower(k)))return base;let vs=names.map(n=>data[n][t][k].v).filter(v=>v!==null),lo=Math.min(...vs),hi=Math.max(...vs);if(lo===hi)return base;let score=(m.v-lo)/(hi-lo);if(lower(k))score=1-score;return base.replace('<td class="','<td style="background-color:hsl('+Math.round(score*120)+' 70% 85%) !important;color:#222" class="')}function visibleNames(t){return names.filter(n=>Object.values(data[n][t]).some(m=>m.v!==null))}function render(){if(!names.length){overview.textContent='No work_* directories found';return}overview.innerHTML=tools.map(t=>`<h2>${t}</h2>${visibleNames(t).length===names.length?'':`<p><small>Hidden (all N/A): ${names.filter(n=>!visibleNames(t).includes(n)).map(esc).join(", ")}</small></p>`}${`<p>${winners(t).length?"Best eligible (Pareto): "+winners(t).map(esc).join(", "):"No eligible run"}. Ranking: ${t==='Genus'?'minimum cell area, power and clock period estimate; setup must pass; all three objectives must be available.':'minimum core area, power and clock period estimate; maximum utilization; setup, hold and verification checks must pass; all objectives must be available.'}</p>`}<table><tr><th>Metric</th>${visibleNames(t).map(n=>`<th class="${winners(t).includes(n)?'best':''}">${esc(n)}${winners(t).includes(n)?' ★':''}</th>`).join('')}</tr>${noteRow(t)}${targetRows(t)}${Object.keys(data[names[0]][t]).filter(k=>!k.startsWith('_')).map(k=>`<tr><th>${k}</th>${visibleNames(t).map(n=>summaryCell(data[n][t][k],t,k).replace('<td class="','<td class="'+(winners(t).includes(n)?'best ':''))).join('')}</tr>`).join('')}</table>`).join('');pair.innerHTML=tools.map(t=>`<h3>${t}</h3><table><tr><th>Metric</th><th>Reference</th><th>Candidate</th><th>Delta B-A</th><th>Delta %</th><th>Assessment</th></tr><tr><th>Notes</th><td class="note">${noteHtml(a.value)}</td><td class="note">${noteHtml(b.value)}</td><td colspan="3"></td></tr>${pairTargets(t)}${Object.keys(data[a.value][t]).map(k=>{let x=data[a.value][t][k],y=data[b.value][t][k],ok=x.v!==null&&y.v!==null&&x.unit===y.unit,d=ok?y.v-x.v:null;let assessment=timing(k)?(!ok?'Unknown':(x.v>=0?'PASS':'FAIL')+' → '+(y.v>=0?'PASS':'FAIL')):!ok?'Unknown':d===0?'Unchanged':higher(k)?(d>0?'Improved':'Worse'):lower(k)?(d<0?'Improved':'Worse'):'No preferred direction';let cl=assessment==='Improved'?'good':assessment==='Worse'?'bad':assessment==='Unknown'?'unknown':'neutral';return `<tr><th>${k}</th>${cell(x,t,k)}${cell(y,t,k)}<td class="${cl}">${ok&&!timing(k)?fmt(d)+(k==='Utilization'?' pp':''):'N/A'}</td><td class="${cl}">${ok&&!timing(k)&&x.v!==0?fmt(100*d/Math.abs(x.v))+'%':'N/A'}</td><td class="${cl}">${assessment}</td></tr>`}).join('')}</table><details><summary>Script diff</summary>${showDiff(diffs[a.value+'|'+b.value][t])}</details>`).join('')}for(const e of [a,b]){e.innerHTML=names.map(n=>`<option>${esc(n)}</option>`).join('');e.onchange=render}if(names.length)b.value=names.at(-1);render();</script>'''.replace('PAYLOAD',payload)
    dest=root/'scratch'/'comparrison.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(page,encoding='utf-8');print(dest)
    for n,ts in data.items():
        for t,ms in ts.items():
            if t.startswith('_'): continue
            if not snap(root/n,t): print(n,t,'no historical script snapshot')
            for k,m in ms.items():
                if m['v'] is None: print(n,t,k,m['status'])
if __name__=='__main__':main()
