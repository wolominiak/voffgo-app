#!/usr/bin/env python3
# VoffGo: wgrywa zwykle kosze (bins.py) do Supabase: bins_import w paczkach, na koncu bins_import_done.
# Uzycie: SUPABASE_URL=... SUPABASE_SECRET=... bins_up.py <run> out/*.bins.gz    Z argumentem "count" zamiast <run> tylko liczy.
import sys, os, json, gzip, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bins import pack

run, files, tiles = sys.argv[1], sys.argv[2:], {}
for f in files:
    n = 0
    for line in gzip.open(f, 'rt'):
        x = json.loads(line); s = tiles.setdefault(x['t'], set()); s.update(tuple(p) for p in x['p']); n += len(x['p'])
    print(f, n, flush=True)
items = [{'t': k, 'n': len(p), 'p': pack(p)} for k, p in tiles.items()]
total = sum(x['n'] for x in items); size = sum(len(x['p']) for x in items)
print('koszy:', total, 'kafelkow:', len(items), 'MB:', round(size / 1e6, 1), flush=True)
for x in sorted(items, key=lambda x: -x['n'])[:8]: print('najwiecej', x['t'], x['n'], 'kB', round(len(x['p']) / 1000))
for name, k in (('Isafjordur', '330:-58'), ('Reykjavik', '320:-55'), ('Warszawa', '261:52'), ('Krakow', '250:49')):
    print(name, len(tiles.get(k, ())))
isl = sum(len(p) for k, p in tiles.items() if 316 <= int(k.split(':')[0]) <= 332 and -62 <= int(k.split(':')[1]) <= -33)
print('Islandia', isl, flush=True)
if run == 'count': sys.exit()

URL = os.environ['SUPABASE_URL'].rstrip('/') + '/rest/v1/rpc/'; KEY = os.environ['SUPABASE_SECRET']
def rpc(name, body, tries=5):
    h = {'apikey': KEY, 'Content-Type': 'application/json'}
    if not KEY.startswith('sb_'): h['Authorization'] = 'Bearer ' + KEY
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL + name, json.dumps(body).encode(), h), timeout=300) as r: return json.loads(r.read() or 'null')
        except Exception as e:
            why = ''
            try: why = e.read().decode()[:300]
            except Exception: pass
            print(name, 'retry', e, why, flush=True)
            if i == tries - 1: raise
            time.sleep(10 * (i + 1))
batch, b = [], 0
for x in items:
    batch.append(x); b += len(x['p'])
    if b > 1_000_000 or len(batch) >= 500: rpc('bins_import', {'run': run, 'items': batch}); batch, b = [], 0
if batch: rpc('bins_import', {'run': run, 'items': batch})
done = rpc('bins_import_done', {'run': run}); print('done', json.dumps(done))
if not (done or {}).get('ok'): sys.exit('import niepelny, stare kosze zostaja')
