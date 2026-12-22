# VoffGo: z pliku OpenStreetMap (GeoJSON Seq z "osmium export") robi liste miejsc dla psow, tak samo jak funkcja "places".
# Uzycie: python3 extract.py < region.geojsonseq | gzip > region.jsonl.gz
import json, re, sys

def kind_of(t):
    if t.get('leisure') == 'dog_park': return 'park'
    if 'dog_excrement' in t.get('waste', ''): return 'bin'
    if t.get('vending') == 'excrement_bags': return 'bags'
    if t.get('amenity') in ('watering_place', 'drinking_water'): return 'water'
    if t.get('amenity') == 'veterinary': return 'vet'
    if t.get('shop') == 'pet': return 'shop'
    if t.get('amenity') == 'animal_boarding': return 'hotel'
    if t.get('amenity') == 'dog_toilet': return 'bin'
    if t.get('shop') == 'pet_grooming': return 'service'
    if t.get('amenity') == 'animal_training' and t.get('animal_training', 'dog') in ('dog', 'dogs', 'yes'): return 'service'
    if t.get('amenity') == 'animal_shelter' and not NOT_DOGS.search(t.get('animal_shelter', '')): return 'shelter'
    if t.get('natural') == 'beach' and t.get('dog') == 'no': return 'beachno'
    if t.get('natural') == 'beach' and t.get('dog') in ('yes', 'leashed', 'unleashed', 'designated'): return 'beach'
    if t.get('dog') == 'no': return 'no'
    if t.get('dog') in ('yes', 'leashed', 'unleashed', 'designated'):
        if venue(t): return 'ok'  # cafes, restaurants, shops, hotels that let dogs in
        if t.get('dog') in ('unleashed', 'designated'): return 'park'  # open ground where a dog may run free
    return None  # a park or meadow that only allows dogs (on a lead) says nothing worth a pin

# Places with staff and a door; the rest (parks, meadows, picnic spots) is open ground.
GROUND = {'picnic_site', 'viewpoint', 'information', 'camp_pitch'}
def venue(t): return 'amenity' in t or 'shop' in t or ('tourism' in t and t['tourism'] not in GROUND)

# shelters only for wild animals, birds or horses are left out
NOT_DOGS = re.compile(r'^(wildlife|bird|birds|horse|horses|bat|bats|hedgehog|reptile|marine|fish|insect)([;, ]|$)')

def wanted(t, node):
    # the same objects the Overpass query in the "places" function asks for
    if t.get('leisure') == 'dog_park' or t.get('amenity') in ('watering_place', 'veterinary', 'animal_boarding', 'dog_toilet', 'animal_training', 'animal_shelter') or t.get('shop') in ('pet', 'pet_grooming'): return True
    if node and ('dog_excrement' in t.get('waste', '') or t.get('vending') == 'excrement_bags' or t.get('amenity') == 'drinking_water'): return True
    return 'dog' in t and ('amenity' in t or 'shop' in t or 'tourism' in t or 'leisure' in t or t.get('natural') == 'beach')

def coords(g):
    c = g['coordinates']
    while c and isinstance(c[0], list) and isinstance(c[0][0], list): c = [p for part in c for p in part]
    return [c] if not isinstance(c[0], list) else c

def osm_id(i):
    # osmium names areas "a" + 2 * way id, or "a" + 2 * relation id + 1
    if i[:1] == 'a' and i[1:].isdigit(): n = int(i[1:]); return ('r%d' % (n // 2)) if n % 2 else ('w%d' % (n // 2))
    return i

# area of a polygon in m2 (outer rings less holes), for the size of a dog run
def area_m2(g):
    import math
    if g.get('type') not in ('Polygon', 'MultiPolygon'): return 0
    def ring(r):
        if len(r) < 3: return 0
        lat0 = math.radians(sum(p[1] for p in r) / len(r)); kx = 111320 * math.cos(lat0); s = 0
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]): s += (x1 * kx) * (y2 * 110540) - (x2 * kx) * (y1 * 110540)
        return abs(s) / 2
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    return sum(ring(p[0]) - sum(ring(h) for h in p[1:]) for p in polys)
SURF = {'grass': 'grass', 'sand': 'sand', 'gravel': 'gravel', 'fine_gravel': 'gravel', 'pebblestone': 'gravel', 'dirt': 'ground', 'ground': 'ground', 'earth': 'ground', 'mud': 'ground',
        'woodchips': 'woodchips', 'artificial_turf': 'turf', 'asphalt': 'paved', 'concrete': 'paved', 'paving_stones': 'paved', 'compacted': 'gravel'}

URL = re.compile(r'^https?://'); done = set()
for line in sys.stdin:
    line = line.strip().lstrip('\x1e')
    if not line: continue
    f = json.loads(line); t = f.get('properties') or {}; oid = osm_id(str(f.get('id', '')))
    if not oid or oid[0] not in 'nwr' or oid in done or not wanted(t, oid[0] == 'n'): continue
    k = kind_of(t)
    if not k or not f.get('geometry'): continue
    pts = coords(f['geometry'])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    lng, lat = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2  # bounding box centre, like Overpass "out center"
    if not (-85 <= lat <= 85): continue
    info = {}
    if t.get('opening_hours'): info['oh'] = t['opening_hours'][:120]
    if k == 'vet' and re.sub(r'\s', '', t.get('opening_hours', '')).lower() in ('24/7', 'mo-su00:00-24:00', '00:00-24:00'): info['h24'] = 1
    if t.get('amenity') == 'dog_toilet': info['what'] = 'dog_toilet'
    if k == 'service': info['what'] = 'groomer' if t.get('shop') == 'pet_grooming' else 'trainer'
    if k == 'shelter': info['what'] = 'shelter'
    web = t.get('website') or t.get('contact:website')
    if web and URL.match(web): info['web'] = web[:200]
    tel = t.get('phone') or t.get('contact:phone')
    if tel and k not in ('ok', 'no', 'beach', 'beachno', 'bin'): info['tel'] = tel[:40]
    if t.get('dog') == 'leashed': info['leash'] = 1
    dc = t.get('dog:conditional')
    if dc: info['cond'] = dc[:100]  # e.g. "no @ (Jun-Sep)": a ban only in season
    if k == 'water' and t.get('seasonal') and t['seasonal'] != 'no': info['seas'] = 1  # turned off in winter
    if k == 'vet' and t.get('emergency') == 'yes': info['em'] = 1
    if t.get('amenity') == 'drinking_water': info['human'] = 1
    if k == 'bin' and t.get('vending') == 'excrement_bags': info['bags'] = 1
    if k == 'park':  # what helps to pick a dog run: fenced, lit, ground, size, water
        fen = t.get('fenced') or ('yes' if t.get('barrier') == 'fence' else '')
        if fen in ('yes', 'no'): info['fen'] = 1 if fen == 'yes' else 0
        if t.get('lit') in ('yes', 'no'): info['lit'] = 1 if t['lit'] == 'yes' else 0
        srf = SURF.get((t.get('surface') or '').split(';')[0])
        if srf: info['srf'] = srf
        m2 = area_m2(f['geometry'])
        if m2 >= 30: info['m2'] = int(round(m2, -1))
        if t.get('drinking_water') == 'yes' or t.get('amenity') == 'drinking_water': info['wat'] = 1
    if k in ('beach', 'beachno'): pass
    elif k in ('ok', 'no'):
        if t.get('amenity'): info['what'] = t['amenity']
        elif t.get('shop'): info['what'] = 'shop'
        elif t.get('tourism'): info['what'] = t['tourism']
        elif t.get('leisure'): info['what'] = t['leisure']
    

    done.add(oid)
    print(json.dumps({'id': oid, 'kind': k, 'lat': round(lat, 6), 'lng': round(lng, 6), 'name': (t.get('name') or None) and t['name'][:80], 'info': info}, ensure_ascii=False, separators=(',', ':')))
