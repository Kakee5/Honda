#!/usr/bin/env python3
import os, json, time, urllib.parse, pathlib, subprocess

TOKEN = None
env = pathlib.Path(__file__).parent / ".env"
for line in env.read_text().splitlines():
    if line.startswith("AIRTABLE_TOKEN="):
        TOKEN = line.split("=", 1)[1].strip()

SOURCES = [
    ("GB3/GP3 DIY 工具", "appKQD0JB0oRvzsfG", "tblODDv9VmF89Cnbb", "gb3_gp3"),
    ("常用推薦地點",     "appli7Gu16H0SEicv", "tblUkhYUJuw0PB6rc", "locations"),
    ("GB5/GB7 DIY 工具", "appmYWVQfbt76HWs2", "tblODDv9VmF89Cnbb", "gb5_gb7"),
]

outdir = pathlib.Path(__file__).parent / "raw"
outdir.mkdir(exist_ok=True)

def fetch(base, table):
    records, offset = [], None
    while True:
        q = {"pageSize": "100"}
        if offset:
            q["offset"] = offset
        url = f"https://api.airtable.com/v0/{base}/{table}?" + urllib.parse.urlencode(q)
        out = subprocess.check_output(
            ["curl", "-s", "-H", f"Authorization: Bearer {TOKEN}", url]
        )
        data = json.loads(out)
        # Airtable reports problems as {"error": ...} with no "records" key. Without
        # this check the old code fell back to [] and happily wrote an empty file,
        # so an expired token silently wiped raw/*.json (and would wipe the whole
        # site on the next build+push). Fail loudly instead.
        if "records" not in data:
            raise SystemExit(
                f"Airtable API error for base {base} table {table}: "
                f"{json.dumps(data.get('error', data), ensure_ascii=False)}"
            )
        records.extend(data["records"])
        offset = data.get("offset")
        if not offset:
            break
        time.sleep(0.25)
    return records

for name, base, table, slug in SOURCES:
    recs = fetch(base, table)
    dest = outdir / f"{slug}.json"
    # Second guard: never replace a populated dump with an empty one. A table that
    # really is empty is indistinguishable here from a silent API/network failure,
    # and the existing file is the only copy of the data outside git.
    if not recs and dest.exists():
        try:
            existing = json.loads(dest.read_text(encoding="utf-8"))
        except Exception:
            existing = []
        if existing:
            raise SystemExit(
                f"{name}: fetched 0 records but raw/{slug}.json already holds "
                f"{len(existing)}. Refusing to overwrite. Check the token/base access."
            )
    dest.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{name}: {len(recs)} records -> raw/{slug}.json")
