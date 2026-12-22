#!/usr/bin/env python3
# VoffGo: z GeoJSON (osmium export) wybiera obszary waznie dla psow i zapisuje je uproszczone, jeden JSON w linii:
#   no     - obszar oznaczony dog=no (park, plaza, cmentarz...), co najmniej 3000 m2; mniejsze zostaja punktami
#   leash  - dog=leashed, tylko na smyczy
#   pl     - polski park narodowy albo rezerwat przyrody bez znacznika dog: ustawa o ochronie przyrody, art. 15 ust. 1 pkt 16,
#            zakazuje wprowadzania psow poza miejscami wyznaczonymi w planie ochrony
#   np     - park narodowy w innym kraju bez znacznika dog: zasady trzeba sprawdzic
#   run    - wybieg dla psow (leisure=dog_park), co najmniej 150 m2; punkt wybiegu ma to samo id
# {"id": "w123", "k": "no", "n": nazwa, "w": strona, "b": [s, w, n, e], "r": [[pierscien, ...], ...]} - pierscienie zapisane jak polyline (5 miejsc).
import sys, json, math

def osm_id(i):
    i = str(i)
    if i[:1] == 'a':  # osmium area id: way 2n, relation 2n+1
        n = int(i[1:]); return ('r' if n % 2 else 'w') + str(n // 2)
    return i

def enc(pts):
    out, pl, pg = [], 0, 0
    for la, lo in pts:
        for v, prev in ((round(la * 1e5), pl), (round(lo * 1e5), pg)):
            d = v - prev; d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20: out.append(chr((0x20 | (d & 0x1f)) + 63)); d >>= 5
            out.append(chr(d + 63))
        pl, pg = round(la * 1e5), round(lo * 1e5)
    return ''.join(out)

def area_m2(ring):
    if len(ring) < 3: return 0
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring)); kx = 111320 * math.cos(lat0); ky = 110540
    s = 0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]): s += (x1 * kx) * (y2 * ky) - (x2 * kx) * (y1 * ky)
    return abs(s) / 2

def simplify(ring, tol):
    """Douglas-Peucker in metres on [lng, lat] points; returns [lat, lng]."""
    if len(ring) < 5: return [[p[1], p[0]] for p in ring]
    lat0 = math.radians(ring[0][1]); kx = 111320 * math.cos(lat0); ky = 110540
    P = [(p[0] * kx, p[1] * ky) for p in ring]; keep = [False] * len(P); keep[0] = keep[-1] = True
    # a closed ring starts and ends in the same point: split it at the point farthest from the start
    far = max(range(len(P)), key=lambda i: (P[i][0] - P[0][0]) ** 2 + (P[i][1] - P[0][1]) ** 2); keep[far] = True
    stack = [(0, far), (far, len(P) - 1)]
    while stack:
        a, b = stack.pop(); ax, ay = P[a]; bx, by = P[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9; best, bi = 0, -1
        for i in range(a + 1, b):
            d = abs(dy * (P[i][0] - ax) - dx * (P[i][1] - ay)) / L
            if d > best: best, bi = d, i
        if best > tol: keep[bi] = True; stack += [(a, bi), (bi, b)]
    return [[round(ring[i][1], 5), round(ring[i][0], 5)] for i in range(len(P)) if keep[i]]

def polish(p):
    t = (p.get('protection_title') or '').lower(); n = p.get('name') or ''
    return 'park narodowy' in t or 'rezerwat' in t or n.endswith('Park Narodowy') or n.lower().startswith('rezerwat')

def kind_of(p):
    dog = p.get('dog')
    if p.get('leisure') == 'dog_park': return 'run'  # outline of a dog run, so it shows where the fence ends
    if dog == 'no': return 'no'
    if dog == 'leashed': return 'leash'
    if dog: return None  # yes, unleashed, designated: nothing to warn about
    park = p.get('boundary') == 'national_park' or p.get('protect_class') == '2'
    reserve = p.get('leisure') == 'nature_reserve' or (p.get('boundary') == 'protected_area' and p.get('protect_class') in ('1', '1a', '1b', '4'))
    if (park or reserve) and polish(p): return 'pl'
    if park: return 'np'
    return None

seen = set()
for line in sys.stdin:
    line = line.strip().lstrip('\x1e')
    if not line: continue
    try: f = json.loads(line)
    except ValueError: continue
    g, p = f.get('geometry') or {}, f.get('properties') or {}
    if g.get('type') not in ('Polygon', 'MultiPolygon'): continue
    k = kind_of(p)
    if not k: continue
    i = osm_id(f.get('id') or p.get('@id') or '')
    if not i or i in seen: continue
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    size = sum(area_m2(pl[0]) - sum(area_m2(h) for h in pl[1:]) for pl in polys)
    if size < {'no': 3000, 'leash': 3000, 'run': 150}.get(k, 1000): continue
    tol = min(60, max(4, math.sqrt(size) / 250))
    out = []
    for pl in polys:
        rings = []
        for j, ring in enumerate(pl):
            if j and area_m2(ring) < size * 0.002: continue  # tiny holes do not matter on a phone
            t = tol; r = simplify(ring, t)
            while len(r) > 700: t *= 1.6; r = simplify(ring, t)
            if len(r) >= 4: rings.append(enc(r))
        if rings: out.append(rings)
    if not out: continue
    xs = [c[0] for pl in polys for c in pl[0]]; ys = [c[1] for pl in polys for c in pl[0]]
    seen.add(i)
    print(json.dumps({'id': i, 'k': k, 'n': (p.get('name') or '')[:120] or None, 'w': (p.get('website') or p.get('contact:website') or '')[:300] or None,
                      'b': [round(min(ys), 5), round(min(xs), 5), round(max(ys), 5), round(max(xs), 5)], 'r': out}, ensure_ascii=False, separators=(',', ':')))
