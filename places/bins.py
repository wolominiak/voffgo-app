#!/usr/bin/env python3
# VoffGo: zwykle kosze uliczne (amenity=waste_basket) z GeoJSON (osmium export). Jest ich duzo i nie maja nazw ani godzin,
# wiec zapisujemy tylko polozenie: wszystkie kosze z kafelka 0.2 x 0.4 stopnia w jednym napisie (polyline, 5 miejsc).
# Kosze na psie odchody pomija, bo te ida osobno jako rodzaj "bin". Uzycie: bins.py < region.geojsonseq | gzip > region.bins.gz
import sys, json, math

def enc(pts):
    out, pl, pg = [], 0, 0
    for la, lo in pts:
        for d in (la - pl, lo - pg):
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20: out.append(chr((0x20 | (d & 0x1f)) + 63)); d >>= 5
            out.append(chr(d + 63))
        pl, pg = la, lo
    return ''.join(out)

def pack(pts):
    # rows of about 200 m read there and back, so neighbours follow each other and the text stays short
    def key(p): r = p[0] // 200; return (r, p[1] if r % 2 else -p[1])
    return enc(sorted(set(pts), key=key))

if __name__ == '__main__':
    tiles = {}
    for line in sys.stdin:
        if 'waste_basket' not in line: continue
        try: f = json.loads(line.strip().lstrip('\x1e'))
        except ValueError: continue
        t, g = f.get('properties') or {}, f.get('geometry') or {}
        if t.get('amenity') != 'waste_basket' or g.get('type') != 'Point': continue
        w = t.get('waste', '')
        if 'dog_excrement' in w or w in ('cigarettes', 'cigarette_butts') or t.get('access') in ('private', 'no'): continue
        lng, lat = g['coordinates'][:2]
        if not (-85 <= lat <= 85): continue
        tiles.setdefault('%d:%d' % (math.floor(lat / 0.2), math.floor(lng / 0.4)), []).append((round(lat * 1e5), round(lng * 1e5)))
    for k, p in tiles.items(): print(json.dumps({'t': k, 'p': sorted(set(p))}, separators=(',', ':')))
