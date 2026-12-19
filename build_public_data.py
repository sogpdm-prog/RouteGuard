"""Refresh bundled public table from the Korea Public Data Portal.

Source: https://www.data.go.kr/data/15029185/standard.do
Only visible table fields are retained. Check source terms before redistribution.
"""
import csv
from html.parser import HTMLParser
from pathlib import Path
import requests

URL = "https://www.data.go.kr/data/15029185/standard.do"

class PublicTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        if tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

def main():
    response = requests.get(URL, timeout=40)
    response.raise_for_status()
    parser = PublicTable()
    parser.feed(response.text)
    records = {}
    for r in parser.rows:
        if len(r) != 16 or not r[0].isdigit():
            continue
        try:
            lat, lon = float(r[12]), float(r[13])
            count = int(r[6])
            deaths, serious = int(r[8] or 0), int(r[9] or 0)
        except ValueError:
            continue
        if not (33 <= lat <= 39 and 124 <= lon <= 132 and count > 0):
            continue
        # Severity is a display heuristic, not an official classification.
        severity = 5 if deaths else 3 if serious else 1
        records[(r[0], r[3], r[5], lat, lon)] = {
            "lat": lat, "lon": lon, "name": r[5], "year": r[1],
            "count": count, "severity": severity, "category": r[2],
            "deaths": deaths, "serious": serious,
        }
    if not records:
        raise RuntimeError("공개 표 형식이 바뀌었거나 자료가 없습니다. 기존 파일을 유지합니다.")
    path = Path(__file__).with_name("public_accidents.csv")
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["lat","lon","name","year","count","severity","category","deaths","serious"])
        writer.writeheader()
        writer.writerows(records.values())
    print("Public records:", len(records), "Years:", sorted({r["year"] for r in records.values()}))

if __name__ == "__main__":
    main()
