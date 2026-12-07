"""Build the NY Layman's AMI tool: pull HUD income limits, BLS wages and NYS DOL regional wages.

Usage:  python build/build_data.py
Needs:  a HUD USER API token, in the HUD_TOKEN environment variable or in hud_token.txt in the project folder;
        a BLS Public Data API key, in the BLS_API_KEY environment variable or in bls_key.txt.
        The address the update feed is published at, in the DATA_URL environment variable or build/config.json
        (optional; without it, pages built here use only their saved copy).

Writes:
  docs/ny-laymans-ami-data.json  the update feed. Every copy of the tool loads it.
  docs/index.html                the tool, with a saved copy of the data built in as a fallback.

The GitHub Action in .github/workflows/update-data.yml runs this every month and publishes the result.
If any source fails a check in validate(), the script stops without writing, so the last good data stays live.
Tokens are read from the environment or local files and are never printed or written to any output.
"""
import collections
import csv
import io
import json
import os
import time
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CONFIG = BUILD / "config.json"
CACHE = BUILD / "cache"            # same-day copies of BLS answers, so a rerun spends no BLS queries (gitignored)
TEMPLATE = ROOT / "src" / "ny-laymans-ami.template.html"
SITE = ROOT / "docs"
FEED = SITE / "ny-laymans-ami-data.json"
PAGE = SITE / "index.html"
NY_COUNTY_COUNT = 62
RSE_MAX = 30  # BLS wages whose mean-wage relative standard error is above this are treated as unreliable (DATA-SOURCES.md)

HUD_API = "https://www.huduser.gov/hudapi/public/"
BLS_API = "https://api.bls.gov/publicAPI/{}/timeseries/data/"
NYSDOL_ZIP = "https://dol.ny.gov/statistics-oewswagezip"
NAME_SUFFIXES = [" HUD Metro FMR Area", " HUD Income Limit Area", " Statutory Exception Area", " MSA"]
NYC_AREA = "New York, NY HUD Metro FMR Area"
NYC_BOROUGHS = {"36005", "36047", "36061", "36081", "36085"}  # Bronx, Kings, New York, Queens, Richmond
USER_AGENT = "ny-laymans-ami-builder (https://github.com/robertfholbrook-creator/NY-Layman-AMI)"


def fetch(url, data=None, headers=None, timeout=90):
    h = {"User-Agent": USER_AGENT}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def retry(fn, what, tries=4, wait=10):
    for attempt in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if attempt == tries - 1:
                raise SystemExit(f"Could not fetch {what}: {e}")
            print(f"  retrying {what}: {e}")
            time.sleep(wait)


# ---------- HUD ----------

def hud_json(path, token):
    return json.loads(fetch(HUD_API + path, headers={"Authorization": "Bearer " + token}))


def hud_data(token):
    """Income limits for each NY county, using the limits of the county's HUD Fair Market Rent area.

    HUD's NYC FMR area has 8 counties. Federal law also has HUD publish separate limits for Westchester and
    Rockland as if each stood alone; this tool uses the 8-county area's limits for them, as decided for the project."""
    counties = retry(lambda: hud_json("fmr/listCounties/NY", token), "HUD county list")
    limits = {}
    for c in counties:
        limits[c["fips_code"]] = retry(lambda: hud_json("il/data/" + c["fips_code"], token)["data"], c["county_name"])
        time.sleep(1.1)  # HUD allows about 60 requests a minute
    fmr = retry(lambda: hud_json("fmr/statedata/NY", token)["data"], "HUD FMR areas")
    fmr_name = {c["fips_code"]: c["metro_name"] for c in fmr["counties"]}

    # One income-limit set per FMR area: where an FMR area holds several HUD income-limit areas, use the one
    # that carries the FMR area's own name (the 8-county NYC area).
    by_il_name = {}
    for fips10, d in limits.items():
        by_il_name.setdefault(d["area_name"], d)
    areas, county_rows = {}, []
    for fips10, d in sorted(limits.items()):
        fname = fmr_name.get(fips10, d["area_name"])
        src = by_il_name.get(fname, d)
        key = src["area_name"]
        if key not in areas:
            areas[key] = {
                "id": "h" + str(len(areas)),
                "name": key,
                "short": short_name(key),
                "mfi": src["median_income"],
                "il30": [src["extremely_low"][f"il30_p{i}"] for i in range(1, 9)],
                "il50": [src["very_low"][f"il50_p{i}"] for i in range(1, 9)],
                "il80": [src["low"][f"il80_p{i}"] for i in range(1, 9)],
                "isNYC": key == NYC_AREA,
            }
        county_rows.append({"fips": fips10[:5], "name": d["county_name"].replace(", NY", ""), "ami": areas[key]["id"],
                            "hpd": fips10[:5] in NYC_BOROUGHS})
    year = next(iter(limits.values()))["year"]
    return list(areas.values()), county_rows, year, fmr["year"]


def short_name(area_name):
    for s in NAME_SUFFIXES:
        if area_name.endswith(s):
            return area_name[: -len(s)]
    return area_name


# ---------- BLS ----------

def bls_series(area_type, area_code, soc, datatype):
    return f"OEU{area_type}{area_code}000000{soc.replace('-', '')}{datatype}"


def bls_fetch(series, key):
    """Latest value of each series. OEWS series hold only the most recent year."""
    CACHE.mkdir(exist_ok=True)
    cache_file = CACHE / f"bls-{date.today().isoformat()}.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    todo = [s for s in series if s not in cache]
    per_call, version = (50, "v2") if key else (25, "v1")
    if todo and not key:
        calls = -(-len(todo) // per_call)
        print(f"  No BLS key: using the keyless API ({calls} requests; BLS allows 25 a day without a key).")
    this_year = date.today().year
    for i in range(0, len(todo), per_call):
        body = {"seriesid": todo[i:i + per_call], "startyear": str(this_year - 2), "endyear": str(this_year)}
        if key:
            body["registrationkey"] = key
        r = retry(lambda: json.loads(fetch(BLS_API.format(version), json.dumps(body).encode(),
                                            {"Content-Type": "application/json"})), "BLS wages")
        if r.get("status") != "REQUEST_SUCCEEDED":
            cache_file.write_text(json.dumps(cache))
            msg = "; ".join(m for m in r.get("message", []) if "No Data" not in m)[:400]
            raise SystemExit(f"BLS refused the request ({r.get('status')}): {msg}\n"
                             "Answers received so far are saved; rerun later today or add a BLS key (SETUP.md).")
        for s in r["Results"]["series"]:
            latest = s["data"][0] if s["data"] else None
            cache[s["seriesID"]] = [latest["value"], latest["year"]] if latest else None
        cache_file.write_text(json.dumps(cache))
        time.sleep(0.5)
    return {s: cache.get(s) for s in series}


def number(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None  # BLS marks unpublished figures with "-", "*" or "#"


def bls_wages(jobs, wage_areas, key):
    """Median annual wage and mean-wage relative standard error for each BLS area, plus statewide medians."""
    series = []
    bls_areas = {k: a for k, a in wage_areas.items() if a["source"] == "BLS"}
    for a in bls_areas.values():
        for j in jobs:
            series += [bls_series("M", a["code"], j["soc"], "13"), bls_series("M", a["code"], j["soc"], "05")]
    for j in jobs:
        series += [bls_series("S", "3600000", j["soc"], "13"), bls_series("S", "3600000", j["soc"], "05")]
    got = bls_fetch(series, key)
    years = collections.Counter(v[1] for v in got.values() if v)
    year = years.most_common(1)[0][0] if years else None

    def pair(area_type, code, soc):
        m, r = got[bls_series(area_type, code, soc, "13")], got[bls_series(area_type, code, soc, "05")]
        return [number(m[0]) if m else None, number(r[0]) if r else None]

    wages = {k: {j["soc"]: pair("M", a["code"], j["soc"]) for j in jobs} for k, a in bls_areas.items()}
    statewide = {j["soc"]: pair("S", "3600000", j["soc"]) for j in jobs}
    return wages, statewide, year


# ---------- NYS DOL ----------

def nysdol_wages(jobs, wage_areas):
    """Median annual wages for NYS DOL Labor Market Regions, from its downloadable OEWS file."""
    raw = retry(lambda: fetch(NYSDOL_ZIP, timeout=120), "NYS DOL wage file")
    z = zipfile.ZipFile(io.BytesIO(raw))
    name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    info = z.getinfo(name)
    file_date = "%04d-%02d-%02d" % info.date_time[:3]
    rows = list(csv.reader(io.StringIO(z.read(name).decode("latin-1"))))
    head = [h.strip().upper() for h in rows[0]]
    col = {h: i for i, h in enumerate(head)}
    for need in ("AREATYPE", "AREA", "SOCCODE", "MEDIAN"):
        if need not in col:
            raise SystemExit(f"NYS DOL file has changed: no {need} column (columns: {head})")
    table = {}
    for r in rows[1:]:
        if len(r) < len(head):
            continue
        table[(r[col["AREATYPE"]].strip(), r[col["AREA"]].strip(), r[col["SOCCODE"]].strip())] = number(r[col["MEDIAN"]].strip())
    out = {}
    for k, a in wage_areas.items():
        if a["source"] == "NYSDOL":
            out[k] = {j["soc"]: [table.get(("10", a["code"], j["soc"])), None] for j in jobs}
    return out, file_date


# ---------- checks and output ----------

def validate(data, previous, wage_cfg):
    problems = []
    fips = [c["fips"] for c in data["counties"]]
    if len(fips) != NY_COUNTY_COUNT or len(set(fips)) != NY_COUNTY_COUNT:
        problems.append(f"expected {NY_COUNTY_COUNT} counties; got {len(set(fips))}")
    missing = [f for f in fips if f not in wage_cfg["counties"]]
    if missing:
        problems.append("counties with no wage area in build/wage_areas.json: " + ", ".join(missing))
    for a in data["amiAreas"]:
        rows = [a["il30"], a["il50"], a["il80"]]
        if not all(len(r) == 8 and all(isinstance(v, (int, float)) and v > 0 for v in r) for r in rows):
            problems.append(f"{a['name']}: a HUD limit is missing")
        elif any(not (rows[0][i] <= rows[1][i] <= rows[2][i]) for i in range(8)):
            problems.append(f"{a['name']}: HUD limits don't rise from 30% to 50% to 80%")
    state_ok = sum(1 for v in data["statewide"].values() if v[0])
    if state_ok < 0.9 * len(data["jobs"]):
        problems.append(f"only {state_ok} of {len(data['jobs'])} jobs have a statewide BLS median")
    for k, w in data["wages"].items():
        ok = sum(1 for v in w.values() if v[0])
        if ok < 0.5 * len(data["jobs"]):
            problems.append(f"{data['wageAreas'][k]['name']}: only {ok} jobs have local wages")
    for v in list(data["statewide"].values()) + [v for w in data["wages"].values() for v in w.values()]:
        if v[0] is not None and not 15000 < v[0] < 400000:
            problems.append(f"a median wage of {v[0]} is out of range")
            break
    if previous and int(data["hud"]["year"]) < int(previous["hud"]["year"]):
        problems.append(f"HUD year went backward: FY{data['hud']['year']} after FY{previous['hud']['year']}")
    if problems:
        raise SystemExit("Data failed checks; nothing written:\n  " + "\n  ".join(problems))


def secret(env, filename):
    # strip(): a key pasted into a GitHub secret can pick up a trailing space or line break.
    f = ROOT / filename
    return (os.environ.get(env) or "").strip() or (f.read_text().strip() if f.exists() else "")


def main():
    hud_token, bls_key = secret("HUD_TOKEN", "hud_token.txt"), secret("BLS_API_KEY", "bls_key.txt")
    if not hud_token:
        raise SystemExit("No HUD token. On GitHub, add the HUD_TOKEN repository secret (SETUP.md); "
                         "on your own computer, put the token in hud_token.txt.")
    if not bls_key and os.environ.get("GITHUB_ACTIONS") == "true":
        raise SystemExit("No BLS key. Add the BLS_API_KEY repository secret (SETUP.md, step 3). "
                         "Without a key BLS allows 25 requests a day, fewer than one build needs.")
    config = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    data_url = os.environ.get("DATA_URL") or config.get("data_url", "")
    jobs = json.loads((BUILD / "occupations.json").read_text(encoding="utf-8"))["jobs"]
    wage_cfg = json.loads((BUILD / "wage_areas.json").read_text(encoding="utf-8"))
    wage_areas = wage_cfg["areas"]
    min_wage = {k: v for k, v in json.loads((BUILD / "minimum_wage.json").read_text(encoding="utf-8")).items() if k != "_about"}
    if int(min_wage["effective"][:4]) < date.today().year:
        print(f"  Note: build/minimum_wage.json is dated {min_wage['effective']}; confirm New York's current rates.")

    print("Fetching HUD income limits (about 75 seconds)...")
    ami_areas, counties, hud_year, fmr_year = hud_data(hud_token)
    print(f"  FY{hud_year}: {len(counties)} counties in {len(ami_areas)} HUD areas")
    for c in counties:
        c["wage"] = wage_cfg["counties"].get(c["fips"])

    print("Fetching BLS wages...")
    wages, statewide, bls_year = bls_wages(jobs, wage_areas, bls_key)
    print(f"  May {bls_year}: {len(wages)} BLS areas")
    print("Fetching NYS DOL regional wages...")
    dol, dol_date = nysdol_wages(jobs, wage_areas)
    wages.update(dol)
    print(f"  NYS DOL file dated {dol_date}: {len(dol)} regions")

    used = {c["wage"] for c in counties}
    data = {
        "hud": {"year": hud_year, "fmrYear": fmr_year},
        "bls": {"period": f"May {bls_year}"},
        "nysdol": {"fileDate": dol_date},
        "rseMax": RSE_MAX,
        "minWage": min_wage,
        "jobs": jobs,
        "amiAreas": ami_areas,
        "wageAreas": {k: a for k, a in wage_areas.items() if k in used},
        "counties": sorted(counties, key=lambda c: c["name"]),
        "wages": {k: v for k, v in wages.items() if k in used},
        "statewide": statewide,
    }
    previous = json.loads(FEED.read_text(encoding="utf-8")) if FEED.exists() else None
    validate(data, previous, wage_cfg)
    same = previous and {k: previous.get(k) for k in data} == json.loads(json.dumps(data))
    today = date.today().isoformat()
    data = {"updated": previous["updated"] if same else today, "checked": today, **data}
    print("  Figures unchanged since " + data["updated"] if same else "  Figures changed; feed updated")

    SITE.mkdir(exist_ok=True)
    FEED.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    saved = {k: v for k, v in data.items() if k != "checked"}  # so the page changes only when figures do
    page = (TEMPLATE.read_text(encoding="utf-8")
            .replace("/*__DATA__*/null", json.dumps(saved, separators=(",", ":")))
            .replace("__DATA_URL__", data_url))
    PAGE.write_text(page, encoding="utf-8")
    print(f"Wrote {FEED.relative_to(ROOT)} ({FEED.stat().st_size // 1024} KB) and {PAGE.relative_to(ROOT)} "
          f"({PAGE.stat().st_size // 1024} KB); feed address: {data_url or '(none set; page uses its saved copy)'}")


if __name__ == "__main__":
    main()
