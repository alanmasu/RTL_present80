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
                v=min(map(float,vals)) if mode=='min' else float(vals[-1])
                return dict(v=v,unit=unit,source=p.as_uri(),status='parsed')
        found.append(p)
    return dict(v=None,unit=unit,source=found[0].as_uri() if found else '',status='unrecognized format' if found else 'missing: '+', '.join(str(p) for p in files))
def collect(r,tool):
    p=r/'reports'; i=tool=='Innovus'; prefix='09_postroute' if i else 'baseline'
    def m(names,patterns,mode='last',unit=''): return metric([q for n in names for q in ([p/n] if (p/n).is_file() else sorted(r.rglob(n)) or [p/n])],patterns,mode,unit)
    def f(s): return prefix+'_'+s+'.rpt'
    area=m([f('area'),f('summary')],[rf'^\s*(?:total (?:cell |instance )?area|cell area|standard cell area|total standard cell area)\s*[:=]\s*({N})(?:\s*(?:um\^?2|µm²))?\s*$'])
    slack=[rf'^\s*slack(?:\s*\([^)]*\))?\s*[:=]?\s*({N})\s*(?:\([^)]*\))?\s*$',rf'^\s*(?:=\s*)?slack\s*[:=]\s*({N})\s*$']
    out={'Cell area':area,'Setup slack':m([f('timing_setup' if i else 'timing')],slack,'min'),'Hold slack':m([f('timing_hold')],slack,'min'),'Total power':m([f('power')],[rf'^\s*total power\s*[:=]\s*({N})\s*$',rf'^\s*total power\s*[:=]\s*({N})\s*W\s*$'],unit='report units')}
    if i:
        out.update({'Core area':m([f('core')],[rf'^Core area:\s*({N})\s*$']),'Utilization':m([f('summary')],[rf'^\s*(?:(?:core|placement|effective|standard cell)\s+)?utili[sz]ation\s*[:=]\s*({N})\s*%\s*$'],unit='%'),'DRC':m(['10_verifyDRC.rpt'],[r'^\s*Total (?:DRC )?violations\s*[:=]\s*(\d+)\s*$',r'^\s*(\d+)\s+violations?\s+found\.?\s*$']),'Connectivity':m(['10_verifyLVS.rpt'],[r'^\s*Total (?:connectivity )?errors\s*[:=]\s*(\d+)\s*$']),'LVS':dict(v=None,unit='',source='',status='not run: verifyConnectivity is not LVS')})
    return out

def snap(r,t):
    a=sorted((r/'script_snapshots').glob(t.lower()+'_*')); return a[-1] if a else None

def diff(a,b,t):
    x,y=snap(a,t),snap(b,t)
    if not x or not y:return 'No historical script snapshots for: '+', '.join(r.name for r,z in ((a,x),(b,y)) if not z)
    out=[]
    for n in sorted({p.name for p in x.iterdir() if p.is_file()}|{p.name for p in y.iterdir() if p.is_file()}):
        out.extend(difflib.unified_diff(read(x/n).splitlines(),read(y/n).splitlines(),fromfile=a.name+'/'+n,tofile=b.name+'/'+n,lineterm=''))
    return '\n'.join(out) or 'No changes'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',nargs='?',default='.');args=ap.parse_args();root=Path(args.root).resolve()
    runs=sorted([p for p in root.glob('work_*') if p.is_dir()],key=lambda p:(0,int(p.name[5:])) if p.name[5:].isdigit() else (1,p.name))
    data={r.name:{t:collect(r,t) for t in ('Innovus','Genus')} for r in runs}
    diffs={a.name+'|'+b.name:{t:diff(a,b,t) for t in ('Innovus','Genus')} for a in runs for b in runs}
    payload=json.dumps([data,diffs]).replace('<','\\u003c')
    page='''<!doctype html><meta charset="utf-8"><title>Run comparison</title><style>body{font:15px system-ui;margin:2em}table{border-collapse:collapse;margin-bottom:2em}td,th{border:1px solid #ccc;padding:.6em;text-align:left}.bad{background:#ffd9d9;color:#9b1515}.good{background:#daf1dc;color:#126329}.unknown{background:#eee;color:#555}.neutral{background:#edf2fa}small{display:block;color:#666}pre{white-space:pre-wrap;background:#eee;padding:1em}input{width:7em}</style><h1>Run comparison</h1><p>Requirements are editable; blank means unspecified. Timing is minimum reported path slack, not sign-off. Compare only equivalent units, views and constraints. Power and area retain report units.</p><div id="overview"></div><h2>Pairwise comparison</h2><label>Reference <select id="a"></select></label> <label>Candidate <select id="b"></select></label><div id="pair"></div><script>const [data,diffs]=PAYLOAD; const names=Object.keys(data), tools=['Innovus','Genus'];const req={};const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));const fmt=v=>Number(v.toPrecision(6));const timing=k=>k.endsWith('slack');const lower=k=>['Cell area','Core area','Total power','DRC','Connectivity'].includes(k);const zero=k=>['DRC','Connectivity'].includes(k);function target(t,k){return req[t+k]??(timing(k)||zero(k)?'0':'')}function cell(m,t,k){if(m.v===null)return `<td class="unknown">N/A<small>${esc(m.status)}</small>${m.source?`<a href="${esc(m.source)}">report</a>`:''}</td>`;let q=target(t,k),cl=timing(k)&&m.v<0?'bad':q===''?'':(timing(k)?m.v>=Number(q):m.v<=Number(q))?'good':'bad';return `<td class="${cl}">${fmt(m.v)} ${esc(m.unit)} <a href="${esc(m.source)}">report</a></td>`}function render(){if(!names.length){overview.textContent='No work_* directories found';return}overview.innerHTML=tools.map(t=>`<h2>${t}</h2><table><tr><th>Metric</th><th>Requirement</th>${names.map(n=>`<th>${esc(n)}</th>`).join('')}</tr>${Object.keys(data[names[0]][t]).map(k=>`<tr><th>${k}</th><td>${k==='LVS'?'Pass':`<input type="number" step="any" data-t="${t}" data-k="${k}" value="${esc(target(t,k))}"> ${timing(k)?'min':'max'}`}</td>${names.map(n=>cell(data[n][t][k],t,k)).join('')}</tr>`).join('')}</table>`).join('');overview.querySelectorAll('input').forEach(e=>e.onchange=()=>{req[e.dataset.t+e.dataset.k]=e.value;render()});pair.innerHTML=tools.map(t=>`<h3>${t}</h3><table><tr><th>Metric</th><th>Reference</th><th>Candidate</th><th>Delta B-A</th><th>Delta %</th><th>Assessment</th></tr>${Object.keys(data[a.value][t]).map(k=>{let x=data[a.value][t][k],y=data[b.value][t][k],ok=x.v!==null&&y.v!==null&&x.unit===y.unit,d=ok?y.v-x.v:null;let assessment=!ok?'Unknown':d===0?'Unchanged':timing(k)?(d>0?'Improved':'Worse'):lower(k)?(d<0?'Improved':'Worse'):'No preferred direction';let cl=assessment==='Improved'?'good':assessment==='Worse'?'bad':assessment==='Unknown'?'unknown':'neutral';return `<tr><th>${k}</th>${cell(x,t,k)}${cell(y,t,k)}<td class="${cl}">${ok?fmt(d)+(k==='Utilization'?' pp':''):'N/A'}</td><td class="${cl}">${ok&&x.v!==0?fmt(100*d/Math.abs(x.v))+'%':'N/A'}</td><td class="${cl}">${assessment}</td></tr>`}).join('')}</table><details><summary>Script diff</summary><pre>${esc(diffs[a.value+'|'+b.value][t])}</pre></details>`).join('')}for(const e of [a,b]){e.innerHTML=names.map(n=>`<option>${esc(n)}</option>`).join('');e.onchange=render}if(names.length)b.value=names.at(-1);render();</script>'''.replace('PAYLOAD',payload)
    dest=root/'scratch'/'comparrison.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(page,encoding='utf-8');print(dest)
    for n,ts in data.items():
        for t,ms in ts.items():
            if not snap(root/n,t): print(n,t,'no historical script snapshot')
            for k,m in ms.items():
                if m['v'] is None: print(n,t,k,m['status'])
if __name__=='__main__':main()
