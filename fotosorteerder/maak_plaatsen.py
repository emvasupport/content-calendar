"""Maakt plaatsen.csv (offline plaatsnamenlijst) uit het pakket geonamescache.

Gebruik: pip download geonamescache --no-deps, pak het uit en draai
    python maak_plaatsen.py pad/naar/cities1000.json
"""
import csv
import json
import sys

bron = sys.argv[1]
with open(bron, encoding="utf-8") as f:
    steden = json.load(f)
with open("plaatsen.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["lat", "lon", "name", "cc", "pop"])
    for s in steden.values():
        w.writerow([round(s["latitude"], 4), round(s["longitude"], 4), s["name"], s["countrycode"], s["population"]])
print(f"{len(steden)} plaatsen geschreven naar plaatsen.csv")
