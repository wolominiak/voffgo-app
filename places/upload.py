# VoffGo: wgrywa miejsca z plikow *.jsonl.gz do Supabase paczkami, a na koncu usuwa punkty, ktorych juz nie ma w zrodlach.
# Punkty z Overture (plik overture*.jsonl.gz) trafiaja tylko wtedy, gdy w poblizu nie ma tego samego miejsca z OpenStreetMap.
# Wymaga zmiennych SUPABASE_URL i SUPABASE_SECRET (klucz serwera, sekret w GitHubie). Uzycie: python3 upload.py run_id plik1.jsonl.gz ...
import gzip, json, math, os, re, sys, time, unicodedata, urllib.request
from difflib import SequenceMatcher

# Words that only say what kind of place it is, so they do not make two names alike.
GENERIC = set('''weterynarz weterynarii weterynaryjna weterynaryjny weterynaryjne gabinet przychodnia klinika lecznica lek lekarz wet vet vets veterinary veterinarian
clinic clinique clinica hospital animal animals pet pets dog dogs zoo sklep shop store sklepik centrum center centre dr med the and der die das und la le les de du el los las del y
tierarzt tierarztpraxis tierklinik praxis veterinaire veterinario veterinaria tienda animalerie dyrlaege dyrlege dyrlakare dyraspitali hundar hunde hund
spolka sp zoo s c ltd gmbh inc llc sa sl as ab ehf'''.split())

def norm(s):
    s = unicodedata.normalize('NFKD', (s or '').lower().replace('ł', 'l')); s = ''.join(c for c in s if not unicodedata.combining(c))
    return [w for w in re.findall(r'[a-z0-9]+', s) if w not in GENERIC and len(w) > 1]
def alike(a, b):
    x, y = norm(a), norm(b)
    if not x or not y: return False
    if set(x) & set(y): return True
    return SequenceMatcher(None, ' '.join(x), ' '.join(y)).ratio() >= 0.75
def metres(a, b):
    k = math.cos(math.radians((a['lat'] + b['lat']) / 2))
    return math.hypot((a['lat'] - b['lat']) * 111320, (a['lng'] - b['lng']) * 111320 * k)

CELL = 0.004  # about 450 m, so a 300 m search looks at neighbouring cells only
def cell(x): return (x['kind'], int(math.floor(x['lat'] / CELL)), int(math.floor(x['lng'] / CELL / max(0.2, math.cos(math.radians(x['lat']))))))
def near(grid, x, r=1):
    k, a, b = cell(x)
    for da in range(-r, r + 1):
        for db in range(-r, r + 1): yield from grid.get((k, a + da, b + db), ())
def phone(x):
    d = re.sub(r'\D', '', (x.get('info') or {}).get('tel') or '')
    return d[-9:] if len(d) >= 7 else ''
def same(grid, x):
    """The same place is already there: same kind within 60 m, within 300 m with a similar name, or within 500 m with the same phone number."""
    p = phone(x)
    for y in near(grid, x, 2 if p else 1):
        d = metres(x, y)
        if d <= 60 or (d <= 300 and alike(x.get('name'), y.get('name'))) or (p and d <= 500 and phone(y) == p): return True
    return False

def main():
    URL, KEY = os.environ['SUPABASE_URL'].rstrip('/'), os.environ['SUPABASE_SECRET']
    def rpc(name, args, tries=5):
        h = {'Content-Type': 'application/json', 'apikey': KEY}
        if not KEY.startswith('sb_'): h['Authorization'] = 'Bearer ' + KEY
        for i in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(URL + '/rest/v1/rpc/' + name, json.dumps(args).encode(), h), timeout=120) as r:
                    b = r.read(); return json.loads(b) if b else None
            except Exception as e:
                why = ''
                try: why = e.read().decode()[:300]
                except Exception: pass
                if i == tries - 1: raise
                print(name, 'retry', e, why, flush=True); time.sleep(10 * (i + 1))
    run, files = sys.argv[1], sys.argv[2:]
    items = merge(files)
    total = 0
    skipped = 0
    def send(part):
        # a batch the server refuses is split in halves, so one bad point is left out instead of stopping the whole import
        nonlocal skipped
        try: rpc('place_import', {'run': run, 'items': part}, tries=3 if len(part) > 1 else 2)
        except Exception as e:
            if len(part) == 1: skipped += 1; print('pominięty', json.dumps(part[0], ensure_ascii=False)[:300], flush=True); return
            h = len(part) // 2; send(part[:h]); send(part[h:])
    for i in range(0, len(items), 2000):
        send(items[i:i + 2000]); total += len(items[i:i + 2000])
        if i % 100000 == 0: print('wgrane', total, flush=True)
    if skipped: print('pominięte punkty:', skipped)
    done = rpc('place_import_done', {'run': run}); print('done', json.dumps(done), flush=True)
    if done and done.get('ok'):
        gone = 0
        while True:  # old places go in small batches, so no call hits the time limit
            n = rpc('place_import_prune', {'run': run}); gone += n or 0
            if not n: break
        print('usuniete stare:', gone)

def merge(files):
    """OpenStreetMap first; then Overture points that are not already there and not twice in Overture."""
    seen, osm, grid = set(), [], {}
    for f in sorted(files, key=lambda f: os.path.basename(f).startswith('overture')):
        extra = os.path.basename(f).startswith('overture')
        rows = [json.loads(l) for l in gzip.open(f, 'rt', encoding='utf-8')]
        if extra: rows.sort(key=lambda x: -x.get('conf', 0))
        kept = 0
        for x in rows:
            if x['id'] in seen: continue  # neighbouring extracts overlap at borders
            if extra and same(grid, x): continue
            x.pop('conf', None); seen.add(x['id']); osm.append(x); grid.setdefault(cell(x), []).append(x); kept += 1
        print(os.path.basename(f), len(rows), '->', kept, flush=True)
    return osm

if __name__ == '__main__': main()
