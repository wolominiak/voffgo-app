#!/bin/bash
# VoffGo: pobiera z Geofabrik kolejne kraje lub kontynenty i zapisuje z kazdego tylko miejsca dla psow.
# Uzycie: regions.sh europe  (kontynent idzie po krajach, jeden plik naraz, zeby zmiescic sie na dysku)
set -euo pipefail
R=$1; D=$(cd "$(dirname "$0")" && pwd); mkdir -p out work; cd work
UA='VoffGo-places/1.0 (contact@voffgo.com)'
curl -sfL -A "$UA" https://download.geofabrik.de/index-v1-nogeom.json -o index.json
LIST=$(python3 -c "
import json,sys; r=sys.argv[1]; f=json.load(open('index.json'))['features']
kids=[x['properties']['id'] for x in f if x['properties'].get('parent')==r]
print(' '.join(kids or [r]))" "$R")
for id in $LIST; do
  url=$(python3 -c "
import json,sys; f=json.load(open('index.json'))['features']
print(next(x['properties']['urls']['pbf'] for x in f if x['properties']['id']==sys.argv[1]))" "$id")
  echo "== $id $url"
  for i in 1 2 3; do curl -sfL -A "$UA" "$url" -o r.pbf && break; sleep 60; done
  osmium tags-filter r.pbf nwr/leisure=dog_park n/waste n/vending=excrement_bags nwr/amenity=watering_place,drinking_water,veterinary,animal_boarding nwr/shop=pet nwr/dog -o f.pbf --overwrite
  rm -f r.pbf
  osmium export f.pbf -f geojsonseq --add-unique-id=type_id -x print_record_separator=false -o f.geojsonseq --overwrite 2>/dev/null
  python3 "$D/extract.py" < f.geojsonseq | gzip > "../out/$id.jsonl.gz"
  echo "$id: $(zcat "../out/$id.jsonl.gz" | wc -l) miejsc"
  rm -f f.pbf f.geojsonseq
done
