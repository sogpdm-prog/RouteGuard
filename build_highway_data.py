"""Build mobile data from the bundled public source files."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).parent

def main():
    with (ROOT / "public_accidents.csv").open(encoding="utf-8-sig", newline="") as f:
        records = [{**r, "lat": float(r["lat"]), "lon": float(r["lon"]),
                    "count": int(r["count"]), "severity": int(r["severity"]),
                    "deaths": int(r["deaths"]), "serious": int(r["serious"]),
                    "source": "보행 등 사고 다발지점"} for r in csv.DictReader(f)]
    with (ROOT / "highway_source.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            try:
                lat, lon = float(r["X좌표"]), float(r["Y좌표"])
                deaths, injuries, count = int(r["사망"]), int(r["부상"]), int(r["건수"])
                year = r["사고연도"][:4]
                if not (33 <= lat <= 39 and 124 <= lon <= 132 and year in ("2023","2024","2025") and count > 0):
                    continue
                records.append(dict(lat=lat, lon=lon,
                    name=r["사고노선"]+" "+r["사고발생이정"]+"km ("+r["방향"]+" 방면)",
                    year=year, count=count, severity=5 if deaths else 3 if injuries else 1,
                    category=r["사고원인"], deaths=deaths, injuries=injuries,
                    source="고속도로 사고", date=r["사고일자"], weather=r["날씨"]))
            except (ValueError, KeyError):
                continue
    (ROOT / "docs" / "accidents.json").write_text(
        json.dumps(records, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Records:", len(records))

if __name__ == "__main__":
    main()
