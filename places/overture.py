# VoffGo: z Overture Maps (otwarte dane firm od Meta, Microsoft, Foursquare i innych) bierze weterynarzy, sklepy zoologiczne,
# hotele dla psow i wybiegi, ktorych czesto brakuje w OpenStreetMap. Czyta tylko potrzebne kolumny prosto z publicznego S3.
# Duplikaty z OpenStreetMap usuwa upload.py. Uzycie: python3 overture.py out/overture.jsonl.gz
import gzip, json, sys, urllib.request
import duckdb

KIND = {
    'veterinary_care': 'vet', 'veterinarian': 'vet', 'animal_hospital': 'vet', 'emergency_pet_hospital': 'vet', 'animal_physical_therapy': 'vet', 'holistic_animal_care': 'vet',
    'animal_and_pet_store': 'shop', 'pet_store': 'shop',
    'pet_boarding': 'hotel',
    'pet_groomer': 'service', 'dog_trainer': 'service', 'pet_training': 'service', 'dog_walker': 'service', 'pet_sitting': 'service',
    'animal_shelter': 'shelter', 'animal_adoption_or_rescue': 'shelter', 'animal_rescue_service': 'shelter', 'pet_adoption': 'shelter',
    'dog_park': 'park',
}
import re
HORSE = re.compile(r'je[zź]dzi|equestr|equit|horse|reit|pferd|cheval|caball|hest|h[aä]st|siod[lł]|saddl|stajni|stable|western', re.I)
WHAT = {'pet_groomer': 'groomer', 'dog_trainer': 'trainer', 'pet_training': 'trainer', 'dog_walker': 'walker', 'pet_sitting': 'sitter'}
out = sys.argv[1]
# The STAC catalogue names the current release (docs.overturemaps.org/getting-data/cloud-sources).
cat = json.load(urllib.request.urlopen(urllib.request.Request('https://stac.overturemaps.org/catalog.json', headers={'User-Agent': 'VoffGo-places/1.0 (contact@voffgo.com)'}), timeout=60))
rel = cat.get('latest') or sorted(l['href'].strip('./').split('/')[0] for l in cat.get('links', []) if l.get('rel') == 'child')[-1]
print('Overture', rel, flush=True)
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET threads=4; SET http_retries=8;")
cats = ', '.join("'%s'" % k for k in KIND)
rows = con.execute(f"""
  select id, names.primary, bbox.xmin::double, bbox.ymin::double, taxonomy.primary, confidence::double, websites[1], phones[1]
  from read_parquet('s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*', hive_partitioning = 1)
  where taxonomy.primary in ({cats}) and confidence >= 0.6 and coalesce(operating_status, 'open') = 'open'
""").fetchall()
n = 0
with gzip.open(out, 'wt', encoding='utf-8') as f:
    for gid, name, lng, lat, cat, conf, web, tel in rows:
        if lat is None or lng is None or not (-85 <= lat <= 85) or not gid: continue
        if KIND[cat] == 'shop' and HORSE.search(name or ''): continue  # riding shops share the category with pet shops
        info = {'src': 'ov'}
        if cat == 'emergency_pet_hospital': info['h24'] = 1
        if KIND[cat] in ('service', 'shelter'): info['what'] = WHAT.get(cat, 'shelter')
        if web and str(web).startswith(('http://', 'https://')): info['web'] = str(web)[:200]
        if tel: info['tel'] = str(tel)[:40]
        f.write(json.dumps({'id': 'o' + str(gid).replace('-', '').lower()[:40], 'kind': KIND[cat], 'lat': round(lat, 6), 'lng': round(lng, 6),
                            'name': (name or None) and str(name)[:80], 'info': info, 'conf': round(conf or 0, 3)}, ensure_ascii=False, separators=(',', ':')) + '\n'); n += 1
print('overture:', n, 'miejsc', flush=True)
