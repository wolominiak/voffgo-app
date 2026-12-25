#!/bin/bash
# VoffGo: pobiera z lustra OpenStreetMap France (download.openstreetmap.fr, aktualizowane codziennie) caly kontynent i zapisuje z niego tylko miejsca dla psow.
# Geofabrik odrzuca polaczenia z serwerow GitHuba, dlatego to lustro. Kontynent idzie w calosci, a gdy nie miesci sie na dysku, po krajach.
# Uzycie: regions.sh europe
set -euo pipefail
R=$1; D=$(cd "$(dirname "$0")" && pwd); OUT=$(pwd)/out; mkdir -p "$OUT"
BASE=${BASE:-https://download.openstreetmap.fr/extracts}
UA='VoffGo-places/1.0 (contact@voffgo.com)'
get() { curl -sSfL -A "$UA" --retry 8 --retry-all-errors --retry-delay 30 --connect-timeout 30 "$@"; }
# the disk with the most free space (on GitHub runners /mnt is often bigger)
W=$(for d in "$PWD" /mnt; do [ -w "$d" ] && echo "$(df -B1 --output=avail "$d" | tail -1) $d"; done | sort -n | tail -1 | cut -d' ' -f2)/vg-work
mkdir -p "$W"; cd "$W"; FREE=${FREE:-$(df -B1 --output=avail . | tail -1)}
size() { get -I "$1" | tr -d '\r' | awk -F': ' 'tolower($1)=="content-length"{n=$2} END{print n+0}'; }
one() {  # one .osm.pbf url -> out/<name>.jsonl.gz
  local url=$1 name=$2
  echo "== $name $url ($(( $(size "$url") / 1000000 )) MB)"
  get "$url" -o r.pbf
  osmium tags-filter r.pbf nwr/leisure=dog_park n/waste n/vending=excrement_bags nwr/amenity=watering_place,drinking_water,veterinary,animal_boarding,dog_toilet,animal_training,animal_shelter nwr/shop=pet,pet_grooming nwr/dog n/amenity=waste_basket r/boundary=national_park,protected_area w/boundary=national_park,protected_area nwr/leisure=nature_reserve -o f.pbf --overwrite
  rm -f r.pbf
  osmium export f.pbf -f geojsonseq --add-unique-id=type_id -x print_record_separator=false -o f.geojsonseq --overwrite 2>/dev/null
  python3 "$D/extract.py" < f.geojsonseq | gzip > "$OUT/$name.jsonl.gz"
  python3 "$D/bins.py" < f.geojsonseq | gzip > "$OUT/$name.bins.gz"
  python3 "$D/areas.py" < f.geojsonseq | gzip > "$OUT/$name.areas.gz"
  echo "$name: $(zcat "$OUT/$name.jsonl.gz" | wc -l) miejsc, $(zcat "$OUT/$name.areas.gz" | wc -l) obszarow"
  rm -f f.pbf f.geojsonseq
}
S=$(size "$BASE/$R-latest.osm.pbf")
echo "dysk: $(( FREE / 1000000000 )) GB wolne w $W, $R: $(( S / 1000000000 )) GB"
if [ "$S" -gt 0 ] && [ $(( S * 12 / 10 )) -lt "$FREE" ]; then
  one "$BASE/$R-latest.osm.pbf" "$R"
else
  LIST=$(get "$BASE/$R/" | grep -oE 'href="[^"/]+-latest\.osm\.pbf"' | sed -E 's/href="(.*)-latest\.osm\.pbf"/\1/' | sort -u)
  [ -n "$LIST" ] || { echo "brak listy krajow dla $R"; exit 1; }
  for c in $LIST; do one "$BASE/$R/$c-latest.osm.pbf" "$R-$c"; done
fi
