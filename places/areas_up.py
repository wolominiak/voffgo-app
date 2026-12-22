#!/usr/bin/env python3
# VoffGo: wgrywa obszary (areas.py) do Supabase: area_import w paczkach, na koncu area_import_done, ktore usuwa obszary z poprzedniego importu.
# Uzycie: SUPABASE_URL=... SUPABASE_SECRET=... areas_up.py <run> out/*.areas.gz
import sys, os, json, gzip, time, urllib.request

URL = os.environ['SUPABASE_URL'].rstrip('/') + '/rest/v1/rpc/'; KEY = os.environ['SUPABASE_SECRET']

def rpc(name, body, tries=5):
    data = json.dumps(body).encode()
    for i in range(tries):
        try:
            r = urllib.request.Request(URL + name, data=data, headers={'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(r, timeout=300) as x: return json.loads(x.read() or 'null')
        except Exception as e:
            why = ''
            try: why = e.read().decode()[:300]
            except Exception: pass
            if i == tries - 1: raise
            print(name, 'retry', e, why, flush=True); time.sleep(10 * (i + 1))

run, files = sys.argv[1], sys.argv[2:]
items, seen = [], set()
for f in files:
    n = 0
    for line in gzip.open(f, 'rt'):
        x = json.loads(line)
        if x['id'] in seen: continue  # a park on a border comes in two extracts
        seen.add(x['id']); items.append(x); n += 1
    print(f, n, flush=True)
print('obszarow:', len(items), {k: sum(1 for x in items if x['k'] == k) for k in ('no', 'leash', 'pl', 'np', 'run')}, flush=True)
batch, size, sent = [], 0, 0
for x in items:
    s = len(json.dumps(x)); batch.append(x); size += s
    if size > 1_500_000 or len(batch) >= 400:
        rpc('area_import', {'run': run, 'items': batch}); sent += len(batch); batch, size = [], 0
        if sent % 4000 < 400: print('wgrane', sent, flush=True)
if batch: rpc('area_import', {'run': run, 'items': batch}); sent += len(batch)
print('done', json.dumps(rpc('area_import_done', {'run': run})))
