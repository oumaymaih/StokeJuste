"""Export local du Knowledge Graph StockJuste en HTML autonome.
Aucune modification du graphe, des sources, de ChromaDB ou de PostgreSQL.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from .graph_builder import BASE, REVIEW, build_graph

DEFAULT_OUTPUT = Path('reports_local/knowledge_graph.html')

HTML = '''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StockJuste — Knowledge Graph</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f9;color:#182b3b;font:14px/1.5 system-ui,sans-serif}header{background:#173b50;color:white;padding:22px 28px}h1{font-size:24px;margin:0}header p{margin:5px 0 0;color:#d5e4ed}main{max-width:1700px;margin:auto;padding:18px} .notice{padding:10px 14px;background:#fff5df;border:1px solid #e9d3a3;border-radius:8px;margin-bottom:14px}.controls{display:flex;flex-wrap:wrap;align-items:end;gap:14px;padding:14px;background:white;border:1px solid #dbe4ec;border-radius:10px}label{display:flex;flex-direction:column;gap:4px;font-weight:600}select,input,button{font:inherit;padding:8px 10px;border:1px solid #b9c8d5;border-radius:6px;background:white;color:#182b3b}button{cursor:pointer}button:hover{background:#e9f2f9}.legend{display:flex;gap:12px;flex-wrap:wrap;padding:12px 2px}.legend label{display:flex;flex-direction:row;align-items:center;font-size:12px;font-weight:500}.dot{width:10px;height:10px;border-radius:3px;display:inline-block}.layout{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:14px}.canvas,aside{background:white;border:1px solid #dbe4ec;border-radius:10px;overflow:hidden}.canvas{overflow:auto;min-height:480px;max-height:78vh}svg{display:block;min-width:900px;width:100%;height:auto}aside{padding:16px;max-height:78vh;overflow:auto}aside h2{font-size:17px;margin:0 0 8px}aside h3{font-size:14px;margin:14px 0 6px}pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;margin:0} .edge{stroke:#94a3b8;stroke-width:1.1;fill:none;opacity:.65}.node{cursor:pointer;outline:none}.node:hover rect,.node:focus rect{stroke-width:3}.node text{pointer-events:none}.selected rect{stroke-width:3}.muted{opacity:.2}.detailbtn{display:block;width:100%;text-align:left;margin:5px 0;font-size:12px}.small{font-size:12px;color:#526779}#stats{margin-left:auto;font-weight:600}.check{display:flex;flex-direction:row;align-items:center;font-size:13px} @media(max-width:900px){.layout{grid-template-columns:1fr}aside{max-height:none}}
</style></head><body><header><h1>StockJuste — Knowledge Graph V1</h1><p>Exploration des situations, stratégies et contraintes du prototype</p></header><main>
<div class="notice">Annotations métier proposées, non certifiées. Ce graphe ne valide ni la conformité ni la sécurité d'un produit. Les références externes ne sont pas des preuves réglementaires vérifiées.</div>
<div class="controls"><label>Vue<select id="strategy"><option value="">Graphe complet</option></select></label><label>Rechercher un nœud<input id="search" placeholder="FEFO, température, STR-001…"></label><label class="check"><input type="checkbox" id="relations"> Libellés des relations</label><button id="reset">Réinitialiser</button><span id="stats"></span></div>
<div class="legend" id="legend"></div><div class="layout"><div class="canvas"><svg id="graph" role="img" aria-label="Graphe interactif des connaissances StockJuste"></svg></div><aside id="details"><h2>Explorer le graphe</h2><p>Cliquer sur un nœud pour afficher ses attributs et les relations visibles. Les flèches indiquent le sens des relations.</p></aside></div><p class="small">Export local autonome · aucune requête réseau · aucun accès aux données commerciales.</p></main>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('data').textContent), nodes=new Map(data.nodes.map(n=>[n.id,n]));
const types={situation:['Situations','#d97706'],strategie:['Stratégies','#2563eb'],donnee:['Données','#0891b2'],contrainte:['Contraintes','#dc2626'],indicateur:['Indicateurs','#7c3aed'],categorie:['Catégories','#16a34a'],reference:['Références','#64748b']};
const order=Object.keys(types), active=new Set(order), svg=document.getElementById('graph'), strategy=document.getElementById('strategy'), search=document.getElementById('search'), labels=document.getElementById('relations'), panel=document.getElementById('details');let selected=null;
const norm=s=>String(s).normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().replaceAll('_',' ');
function html(tag,text,parent){const el=document.createElement(tag);if(text!=null)el.textContent=text;if(parent)parent.append(el);return el;}
function el(tag,attrs={},parent=svg){const x=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);parent.append(x);return x;}
for(const n of data.nodes.filter(n=>n.type==='strategie').sort((a,b)=>a.id.localeCompare(b.id))){const opt=html('option',n.label,strategy);opt.value=n.id;}
for(const [type,[name,color]] of Object.entries(types)){const l=html('label',null,document.getElementById('legend')), c=html('input',null,l);c.type='checkbox';c.checked=true;c.addEventListener('change',()=>{c.checked?active.add(type):active.delete(type);draw()});const dot=html('span',null,l);dot.className='dot';dot.style.background=color;html('span',name,l);}
function visible(){const center=strategy.value;let ids=new Set(center?[center]:nodes.keys());if(center)for(const e of data.edges){if(e.source===center)ids.add(e.target);if(e.target===center)ids.add(e.source);}const ns=data.nodes.filter(n=>ids.has(n.id)&&active.has(n.type));ids=new Set(ns.map(n=>n.id));return {ns,es:data.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)&&(!center||e.source===center||e.target===center))};}
function draw(){const {ns,es}=visible();svg.replaceChildren();const pos=new Map(), columns=order.filter(t=>ns.some(n=>n.type===t));const colw=200,w=Math.max(900,columns.length*colw+24);let h=480;for(const t of columns)h=Math.max(h,60+ns.filter(n=>n.type===t).length*64);svg.setAttribute('viewBox',`0 0 ${w} ${h}`);const defs=el('defs'), marker=el('marker',{id:'arrow',markerWidth:7,markerHeight:7,refX:6,refY:3.5,orient:'auto'},defs);el('path',{d:'M0 0 L7 3.5 L0 7 Z',fill:'#64748b'},marker);
columns.forEach((t,i)=>{const group=ns.filter(n=>n.type===t).sort((a,b)=>a.id.localeCompare(b.id)),x=(i+.5)*w/columns.length;const head=el('text',{x,y:24,'text-anchor':'middle',fill:types[t][1],'font-size':13,'font-weight':700});head.textContent=types[t][0]+' ('+group.length+')';group.forEach((n,j)=>pos.set(n.id,{x,y:60+j*64}));});
const q=norm(search.value.trim()), matches=new Set(ns.filter(n=>!q||norm(n.label+' '+n.id).includes(q)).map(n=>n.id));
for(const e of es){const a=pos.get(e.source),b=pos.get(e.target),dx=b.x-a.x,dy=b.y-a.y;let x1,y1,x2,y2;if(Math.abs(dx)>5){const s=Math.sign(dx);x1=a.x+s*86;x2=b.x-s*86;y1=a.y;y2=b.y;}else{x1=a.x+86;x2=b.x+86;y1=a.y;y2=b.y;}const bend=Math.abs(dx)>5?(x1+x2)/2:x1+18;const path=el('path',{d:`M${x1} ${y1} C${bend} ${y1} ${bend} ${y2} ${x2} ${y2}`,class:'edge','marker-end':'url(#arrow)'});if(selected&&selected!==e.source&&selected!==e.target)path.style.opacity=.14;if(labels.checked){const t=el('text',{x:bend,y:(y1+y2)/2-4,'text-anchor':'middle','font-size':8,fill:'#475569','paint-order':'stroke',stroke:'white','stroke-width':3});t.textContent=e.relation;}}
for(const n of ns){const p=pos.get(n.id), color=types[n.type][1],g=el('g',{class:'node'+(selected===n.id?' selected':'')+(!matches.has(n.id)?' muted':''),tabindex:0,role:'button','aria-label':n.label});el('rect',{x:p.x-86,y:p.y-24,width:172,height:48,rx:7,fill:color+'12',stroke:color,'stroke-width':1.2},g);const title=el('title',{},g);title.textContent=n.label;const words=n.label.replaceAll('_',' ').split(/\\s+/), lines=[''];for(const word of words){const i=lines.length-1;if((lines[i]+' '+word).trim().length>25&&lines[i])lines.push(word);else lines[i]=(lines[i]+' '+word).trim();}const text=el('text',{x:p.x,y:p.y-(Math.min(3,lines.length)-1)*6+4,'text-anchor':'middle','font-size':11,fill:'#182b3b'},g);lines.slice(0,3).forEach((l,i)=>{const span=el('tspan',{x:p.x,dy:i?12:0},text);span.textContent=l.length>26?l.slice(0,23)+'…':i===2&&lines.length>3?l+'…':l;});g.addEventListener('click',()=>show(n.id));g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show(n.id)}});}
document.getElementById('stats').textContent=`${ns.length}/${data.nodes.length} nœuds · ${es.length}/${data.edges.length} relations`+(q?` · ${matches.size} correspondances`:'');}
function show(id){selected=id;const n=nodes.get(id);panel.replaceChildren();html('h2',n.label,panel);html('p',`${n.id} · ${types[n.type][0]}`,panel).className='small';for(const [key,value] of Object.entries(n)){if(['id','type','label'].includes(key))continue;html('h3',key.replaceAll('_',' '),panel);html('pre',typeof value==='object'?JSON.stringify(value,null,2):String(value),panel);}html('h3','Relations du nœud (graphe complet)',panel);for(const e of data.edges.filter(e=>e.source===id||e.target===id)){const out=e.source===id,other=nodes.get(out?e.target:e.source),button=html('button',`${out?'→':'←'} ${e.relation} : ${other.label}`,panel);button.className='detailbtn';button.addEventListener('click',()=>{if(!visible().ns.some(n=>n.id===other.id)){strategy.value='';active.add(other.type);for(const c of document.querySelectorAll('#legend input'))c.checked=true;order.forEach(t=>active.add(t));}show(other.id);});if(e.condition)html('p',e.condition,panel).className='small';}draw();}
strategy.addEventListener('change',()=>{selected=null;panel.replaceChildren();html('h2','Explorer la vue',panel);html('p','Sélectionner un nœud pour lire ses détails.',panel);draw();});search.addEventListener('input',draw);labels.addEventListener('change',draw);document.getElementById('reset').addEventListener('click',()=>{strategy.value='STR-002';search.value='';labels.checked=false;order.forEach(t=>active.add(t));document.querySelectorAll('#legend input').forEach(c=>c.checked=true);show('STR-002');});strategy.value='STR-002';show('STR-002');
</script></body></html>'''


def export_graph(graph, output):
    data = {'nodes': [{'id': n, **attrs} for n, attrs in graph.nodes(data=True)],
            'edges': [{'source': a, 'target': b, **attrs} for a,b,attrs in graph.edges(data=True)]}
    payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as f:
        f.write(HTML.replace('__DATA__', payload, 1))
    return output.resolve()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, default=BASE)
    p.add_argument('--review', type=Path, default=REVIEW)
    p.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = p.parse_args()
    try:
        graph = build_graph(args.base, args.review)
        out = export_graph(graph, args.output)
        print('=== VISUALISATION KNOWLEDGE GRAPH STOCKJUSTE ===')
        print('Noeuds exportes :', graph.number_of_nodes())
        print('Relations exportees :', graph.number_of_edges())
        print('Rapport HTML :', out)
        print('Aucune modification de PostgreSQL, ChromaDB ou des sources.')
        return 0
    except FileExistsError:
        p.error('Le rapport existe déjà. Choisir un autre --output.')
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        print('ERREUR :', exc)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
