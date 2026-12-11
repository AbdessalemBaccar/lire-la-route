"""Download the sign drawings of the "Road signs of Tunisia" page on Wikimedia Commons, for
the signs that match one of our classes, with their licence.

    python tools/wikimedia_signs.py

Tunisia uses the French sign system, so the page lists French drawings plus the Tunisian
stop and give-way signs. Each file is downloaded as a 320 px PNG rendered by Wikimedia (no
SVG library needed). A file is kept only if its licence is public domain or Creative Commons.
Result: data/wikimedia/<class>__<file>.png and data/wikimedia/licences.csv
"""
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "wikimedia"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "road-sign-student-project/1.0 (educational, non-commercial)"}

# French sign code (file name on the page) -> our class
MAPPING = {
    "France_road_sign_A1a.svg": "warn_right_curve",
    "France_road_sign_A1b.svg": "warn_left_curve",
    "France_road_sign_A2b.svg": "warn_hump",
    "France_road_sign_A4.svg": "warn_slippery_road",
    "France_road_sign_A9.svg": "warn_tram",
    "France_road_sign_A13a.svg": "warn_children",
    "France_road_sign_A13b.svg": "warn_crosswalk",
    "France_road_sign_A14.svg": "warn_other_dangers",
    "France_road_sign_A15a1.svg": "warn_domestic_animals",
    "France_road_sign_A15b.svg": "warn_wild_animals",
    "France_road_sign_A17.svg": "warn_traffic_light",
    "France_road_sign_A18.svg": "warn_two_way_traffic",
    "France_road_sign_A21.svg": "warn_cyclists",
    "Yield_sign_(Tunisia).svg": "prio_give_way",
    "Stop_sign_(Tunisia).svg": "prio_stop",
    "France_road_sign_B1.svg": "forb_no_entry",
    "France_road_sign_B2a.svg": "forb_turn_left",
    "France_road_sign_B2b.svg": "forb_turn_right",
    "France_road_sign_B2c.svg": "forb_u_turn",
    "France_road_sign_B3.svg": "forb_overtake_car",
    "France_road_sign_B3a.svg": "forb_overtake_trucks",
    "France_road_sign_B6a1.svg": "forb_no_parking",
    "France_road_sign_B6d.svg": "forb_no_stopping",
    "France_road_sign_B8.svg": "forb_trucks",
    "France_road_sign_C1a.svg": "info_parking",
    "France_road_sign_C12.svg": "info_one_way",
}
for n in (5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 130):
    MAPPING[f"France_road_sign_B14_({n}).svg"] = f"forb_speed_over_{n}"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
        return r.read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = list(MAPPING)
    rows = []
    for i in range(0, len(files), 40):
        titles = "|".join("File:" + f for f in files[i:i + 40])
        query = urllib.parse.urlencode({"action": "query", "titles": titles, "prop": "imageinfo",
                                        "iiprop": "url|extmetadata", "iiurlwidth": 320,
                                        "format": "json", "formatversion": 2})
        pages = json.loads(get(f"{API}?{query}"))["query"]["pages"]
        for page in pages:
            name = page["title"][5:].replace(" ", "_")
            if "imageinfo" not in page:
                rows.append({"file": name, "class": MAPPING.get(name, "?"), "licence": "MISSING"})
                continue
            info = page["imageinfo"][0]
            meta = info.get("extmetadata", {})
            licence = meta.get("LicenseShortName", {}).get("value", "unknown")
            row = {"file": name, "class": MAPPING[name], "licence": licence,
                   "url": info["descriptionurl"]}
            ok = any(k in licence.lower() for k in ("public domain", "cc", "pd"))
            if ok:
                target = OUT / f"{MAPPING[name]}__{Path(name).stem}.png"
                if not target.exists():
                    target.write_bytes(get(info["thumburl"]))
                    time.sleep(0.2)
            row["used"] = "yes" if ok else "no (licence)"
            rows.append(row)
    with open(OUT / "licences.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["file", "class", "licence", "used", "url"])
        w.writeheader()
        w.writerows(rows)
    used = sum(r.get("used") == "yes" for r in rows)
    print(f"{used} of {len(rows)} drawings downloaded to {OUT}")
    for r in rows:
        if r.get("used") != "yes":
            print("  not used:", r["file"], r["licence"])


if __name__ == "__main__":
    main()
