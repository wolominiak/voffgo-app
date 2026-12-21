# VoffGo: wgrywa miejsca z plikow *.jsonl.gz do Supabase paczkami, a na koncu usuwa punkty, ktorych juz nie ma w OpenStreetMap.
# Wymaga zmiennych SUPABASE_URL i SUPABASE_SECRET (klucz serwera, sekret w GitHubie). Uzycie: python3 upload.py run_id plik1.jsonl.gz ...
import gzip, json, os, sys, time, urllib.request

URL, KEY = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SECRET']
def rpc(name, args, tries=5):
    h = {'Content-Type': 'application/json', 'apikey': KEY}
    if not KEY.startswith('sb_'): h['Authorization'] = 'Bearer ' + KEY
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL + '/rest/v1/rpc/' + name, json.dumps(args).encode(), h), timeout=120) as r:
                b = r.read(); return json.loads(b) if b else None
        except Exception as e:
            if i == tries - 1: raise
            print(name, 'retry', e, flush=True); time.sleep(10 * (i + 1))

run, files = sys.argv[1], sys.argv[2:]
seen, batch, total = set(), [], 0
def send():
    global batch, total
    if batch: rpc('place_import', {'run': run, 'items': batch}); total += len(batch); batch = []
for f in files:
    for line in gzip.open(f, 'rt', encoding='utf-8'):
        x = json.loads(line)
        if x['id'] in seen: continue  # neighbouring extracts overlap at borders
        seen.add(x['id']); batch.append(x)
        if len(batch) >= 2000: send()
    print(f, total, flush=True)
send()
print('done', json.dumps(rpc('place_import_done', {'run': run})))
