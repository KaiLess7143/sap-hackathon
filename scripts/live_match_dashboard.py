#!/usr/bin/env python3
"""Read-only local dashboard for one SpiceRush live log directory.

No API key or connection to the game server is used here. Open through an SSH
tunnel; this server binds to loopback by default.
"""
from __future__ import annotations

import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from urllib.parse import urlsplit


HTML = r'''<!doctype html><html lang="ro"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpiceRush · UPBeee live</title><style>
:root{color-scheme:dark;--bg:#0e1420;--card:#192334;--line:#344054;--muted:#a9b5c7;--text:#f7f3e8;--gold:#ffcb6b;--green:#73d3a6;--red:#ff8c90}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 80% 0,#223149,var(--bg) 42%);color:var(--text);font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1180px;margin:auto;padding:28px 18px 60px}header{display:flex;justify-content:space-between;align-items:start;gap:12px;flex-wrap:wrap;margin-bottom:20px}
h1{font-size:clamp(28px,4vw,46px);margin:0;letter-spacing:-.03em}h2{font-size:18px;margin:0 0 15px}.eyebrow{color:var(--gold);font-weight:700;letter-spacing:.15em;text-transform:uppercase;font-size:12px}
.sub,.muted{color:var(--muted)}.badge{border:1px solid var(--line);border-radius:999px;padding:8px 13px;background:#17283a;font-weight:700}
.badge.ok{color:var(--green)}.badge.bad{color:var(--red)}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.card{background:var(--card);border:1px solid var(--line);border-radius:17px;padding:18px;box-shadow:0 14px 35px #0002}
.metric .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em}.metric .value{font-size:clamp(24px,3vw,34px);font-weight:800;line-height:1.2;margin-top:8px}.metric .detail{font-size:12px;color:var(--muted);margin-top:5px}
.wide{grid-column:span 3}.side{grid-column:span 1}.half{grid-column:span 2}.section{margin-top:14px}.stores{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.store{padding:14px;border:1px solid var(--line);border-radius:12px;background:#111b2b}.store strong{display:block;color:var(--gold);font-size:17px}.store small{color:var(--muted)}
canvas{width:100%;height:230px;display:block}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.06em}td,th{padding:7px 8px;border-bottom:1px solid #ffffff13}tr.us{background:#ffcb6b1b;color:var(--gold);font-weight:800}.events{list-style:none;padding:0;margin:0;max-height:300px;overflow:auto}.events li{padding:7px 0;border-bottom:1px solid #ffffff13;font-size:13px}.events time{color:var(--muted);margin-right:8px}.err{color:var(--red)}footer{margin-top:18px;color:var(--muted);font-size:12px}
@media(max-width:850px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.wide,.side,.half{grid-column:span 2}}@media(max-width:550px){.grid{grid-template-columns:1fr}.wide,.side,.half{grid-column:span 1}.stores{grid-template-columns:1fr}}
</style></head><body><main><header><div><div class="eyebrow">SpiceRush · finală</div><h1>UPBeee live</h1><div id="subtitle" class="sub">Se citesc logurile locale…</div></div><div id="health" class="badge">Conectare…</div></header>
<div class="grid"><div class="card metric"><div class="label">Fază / tick</div><div id="phase" class="value">—</div><div id="progress" class="detail">—</div></div><div class="card metric"><div class="label">Net worth</div><div id="worth" class="value">—</div><div class="detail">Scorul urmărit de bot</div></div><div class="card metric"><div class="label">Numerar</div><div id="cash" class="value">—</div><div class="detail">Sold disponibil</div></div><div class="card metric"><div class="label">Rang / contracte</div><div id="rank" class="value">—</div><div id="contracts" class="detail">—</div></div></div>
<div class="grid section"><section class="card wide"><h2>Evoluția averii și a numerarului</h2><canvas id="chart"></canvas><div class="muted">Auriu: net worth · Verde: numerar · actualizare la 2 secunde</div></section><section class="card side"><h2>Magazinele noastre</h2><div id="stores" class="stores"></div></section></div>
<div class="grid section"><section class="card half"><h2>Clasament live</h2><table><thead><tr><th>#</th><th>Echipă</th><th>Net worth</th></tr></thead><tbody id="board"></tbody></table></section><section class="card half"><h2>Acțiuni recente</h2><ul id="events" class="events"></ul></section></div>
<footer>Panou local, doar citire din fișiere. Nu folosește cheia API și nu deschide un al doilea stream către joc. <span id="updated"></span></footer></main>
<script>
const fmt=n=>typeof n==='number'?new Intl.NumberFormat('ro-RO').format(n):'—';
function node(t,c){let x=document.createElement(t);if(c)x.className=c;return x}
function set(id,s){document.getElementById(id).textContent=s}
function chart(points){const c=document.getElementById('chart'),d=devicePixelRatio||1,w=c.clientWidth,h=230;c.width=w*d;c.height=h*d;const x=c.getContext('2d');x.scale(d,d);x.clearRect(0,0,w,h);if(!points.length)return;const vals=points.flatMap(p=>[p.worth,p.cash]).filter(Number.isFinite),lo=Math.min(...vals)*.92,hi=Math.max(...vals)*1.05||1;x.strokeStyle='#ffffff20';for(let i=0;i<5;i++){let y=15+i*(h-35)/4;x.beginPath();x.moveTo(0,y);x.lineTo(w,y);x.stroke()}function line(key,color){x.strokeStyle=color;x.lineWidth=2.5;x.beginPath();points.forEach((p,i)=>{let xx=8+i*(w-16)/Math.max(1,points.length-1),yy=h-18-(p[key]-lo)*(h-35)/Math.max(1,hi-lo);i?x.lineTo(xx,yy):x.moveTo(xx,yy)});x.stroke()}line('worth','#ffcb6b');line('cash','#73d3a6')}
function draw(s){set('subtitle',`${s.game||'Joc'} · harta ${s.map_id??'—'} · ${s.team}`);let b=document.getElementById('health');b.textContent=s.phase==='FINISHED'?'Partidă încheiată':s.bot_alive?'Bot activ':'Bot oprit';b.className='badge '+(s.bot_alive||s.phase==='FINISHED'?'ok':'bad');set('phase',`${s.phase||'—'} · ${s.tick??'—'}`);set('progress',s.phase==='PLAYING'?`din ${s.playing_ticks} tickuri estimate`:'Licitație sau lobby');set('worth',fmt(s.worth));set('cash',fmt(s.cash));set('rank',s.rank?`${s.rank} / ${s.board.length}`:'—');set('contracts',`${s.contracts??0} contracte active · ${s.stores.length} magazine`);chart(s.history);
let st=document.getElementById('stores');st.replaceChildren();for(const q of s.stores){let e=node('div','store'),a=node('strong'),z=node('div'),id=node('small');a.textContent=q.name;z.textContent=q.zones.map(v=>`${v.name} (${fmt(v.population)} loc.)`).join(' · ')||'Zonă necunoscută';id.textContent=`ID ${q.server_id} · rating ${q.rating??'—'}`;e.append(a,z,id);st.append(e)}if(!s.stores.length)st.textContent='Niciun magazin încă.';
let board=document.getElementById('board');board.replaceChildren();s.board.forEach((q,i)=>{let tr=node('tr',q.teamName===s.team?'us':'');for(let v of [i+1,q.teamName,fmt(q.score)]){let td=node('td');td.textContent=v;tr.append(td)}board.append(tr)});
let ev=document.getElementById('events');ev.replaceChildren();[...s.actions].reverse().forEach(q=>{let li=node('li',q.status>=400?'err':''),time=node('time');time.textContent=new Date(q.ts).toLocaleTimeString('ro-RO');li.append(time,document.createTextNode(`${q.method} ${q.path} → ${q.status}${q.detail?' · '+q.detail:''}`));ev.append(li)});set('updated',`Ultima citire: ${new Date().toLocaleTimeString('ro-RO')}`)}
async function poll(){try{const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);draw(await r.json())}catch(e){let b=document.getElementById('health');b.textContent='Panou deconectat';b.className='badge bad'}}poll();setInterval(poll,2000);
</script></body></html>'''


class LiveSnapshot:
    def __init__(self, directory: Path, team: str, bot_pid: int, playing_ticks: int, follow_dirs=()):
        self.directory, self.team, self.bot_pid, self.playing_ticks = directory, team, bot_pid, playing_ticks
        self.follow_dirs = tuple(follow_dirs)
        self.positions = {}
        self.lock = threading.Lock()
        self.state = {}
        self.decision = {}
        self.board = []
        self.event_phase = None
        self.event_tick = None
        self.actions = deque(maxlen=18)
        self.history = deque(maxlen=600)

    def _follow_latest(self):
        candidates = [self.directory]
        for root in self.follow_dirs:
            if root.is_dir():
                candidates.extend(path for path in root.iterdir() if path.is_dir() and (path / 'events.jsonl').is_file())
        # Worktree checkout rewrites directory mtimes for historical logs;
        # the UTC timestamp in the run name is the reliable game order.
        latest = max(candidates, key=lambda path: path.name)
        if latest == self.directory:
            return
        self.directory = latest
        self.positions.clear()
        self.state, self.decision, self.board = {}, {}, []
        self.event_phase, self.event_tick = None, None
        self.actions.clear()
        self.history.clear()

    def _bot_alive(self):
        if self.bot_pid and Path(f'/proc/{self.bot_pid}').exists():
            return True
        proc = Path('/proc')
        if not proc.is_dir():
            return False
        for path in proc.iterdir():
            if not path.name.isdigit():
                continue
            try:
                args = (path / 'cmdline').read_bytes().decode().split('\0')
            except (OSError, UnicodeError):
                continue
            if 'bot.training.play_live' not in args and not any(arg.endswith('final_apex_standby.py') for arg in args):
                continue
            for flag in ('--team', '--expected-team'):
                if flag in args and args.index(flag) + 1 < len(args) and args[args.index(flag) + 1] == self.team:
                    self.bot_pid = int(path.name)
                    return True
        return False

    def _lines(self, filename):
        path = self.directory / filename
        if not path.is_file():
            return
        with path.open(encoding='utf-8') as file:
            old = self.positions.get(filename, 0)
            if file.seek(0, os.SEEK_END) < old:
                old = 0
            file.seek(old)
            for line in file:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue
            self.positions[filename] = file.tell()

    def snapshot(self):
        with self.lock:
            self._follow_latest()
            for row in self._lines('http.jsonl'):
                if row.get('method') == 'GET' and row.get('path') == '/game/state' and row.get('status') == 200 and isinstance(row.get('reply'), dict):
                    self.state = row['reply']
                elif row.get('method') != 'GET':
                    body = row.get('body') if isinstance(row.get('body'), dict) else {}
                    detail = ', '.join(f'{k}={body[k]}' for k in ('roundId', 'amount', 'storeId', 'price', 'quantityPerTick') if k in body)
                    self.actions.append({'ts': row.get('ts'), 'method': row.get('method'), 'path': row.get('path'), 'status': row.get('status'), 'detail': detail})
            for row in self._lines('events.jsonl'):
                if row.get('kind') == 'event' and row.get('event') == 'tick' and isinstance(row.get('parsed'), dict):
                    data = row['parsed']
                    self.event_phase = data.get('phase')
                    self.event_tick = data.get('tick')
                    if isinstance(data.get('leaderboard'), list):
                        self.board = data['leaderboard']
            for row in self._lines('decisions.jsonl'):
                self.decision = row
                obs = row.get('obs') or {}
                if row.get('phase') == 'PLAYING' and isinstance(obs.get('net_worth'), (int, float)):
                    point = {'tick': row.get('tick'), 'worth': obs['net_worth'], 'cash': obs.get('balance', 0)}
                    if self.history and self.history[-1]['tick'] == point['tick']:
                        self.history[-1] = point
                    else:
                        self.history.append(point)
            obs = self.decision.get('obs') or {}
            raw_stores = sorted(self.state.get('stores') or [], key=lambda s: s.get('id', 0))
            zones = self.state.get('zones') or []
            stores = []
            for index in obs.get('stores') or []:
                if not isinstance(index, int) or index < 0 or index >= len(raw_stores):
                    continue
                store = raw_stores[index]
                stores.append({'name': store.get('name'), 'server_id': store.get('id'), 'rating': store.get('rating'),
                               'zones': [{'name': z.get('name'), 'population': z.get('population')} for z in zones if store.get('id') in z.get('storeIds', [])]})
            rank = next((i + 1 for i, row in enumerate(self.board) if row.get('teamName') == self.team), None)
            phase = self.event_phase if self.event_phase == 'FINISHED' else self.decision.get('phase') or self.event_phase or self.state.get('phase')
            tick = self.event_tick if phase == 'FINISHED' else self.decision.get('tick')
            return {'team': self.team, 'game': self.state.get('gameName'), 'run': self.directory.name, 'map_id': self.state.get('mapId'),
                    'phase': phase, 'tick': tick, 'playing_ticks': self.playing_ticks,
                    'cash': obs.get('balance'), 'worth': obs.get('net_worth'), 'contracts': obs.get('contracts'),
                    'stores': stores, 'rank': rank, 'board': self.board, 'history': list(self.history),
                    'actions': list(self.actions), 'bot_alive': self._bot_alive()}


def serve(directory: Path, team: str, bot_pid: int, playing_ticks: int, host: str, port: int, follow_dirs=()):
    state = LiveSnapshot(directory, team, bot_pid, playing_ticks, follow_dirs)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == '/':
                body, mime = HTML.encode(), 'text/html; charset=utf-8'
            elif path == '/api/status':
                body, mime = json.dumps(state.snapshot(), ensure_ascii=False).encode(), 'application/json; charset=utf-8'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((host, port), Handler)
    print(f'Dashboard listening at http://{host}:{port} for {directory}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--logs', required=True, type=Path)
    parser.add_argument('--team', required=True)
    parser.add_argument('--bot-pid', type=int, required=True)
    parser.add_argument('--playing-ticks', type=int, default=500)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8787)
    parser.add_argument('--follow-dir', type=Path, action='append', default=[], help='switch to a newer game log directory')
    args = parser.parse_args()
    serve(args.logs, args.team, args.bot_pid, args.playing_ticks, args.host, args.port, args.follow_dir)
