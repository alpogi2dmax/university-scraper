"""
UC Berkeley — Course Scraper → CSV
API: Coursedog (app.coursedog.com) — pure requests, no Playwright needed

Run:
    python3 scrape_berkeley.py          # full scrape
    python3 scrape_berkeley.py --test   # COMPSCI, MATH, PHYSICS only
Output:
    berkeley_courses.csv
"""

import requests
import csv
import re
import time
import sys

BASE       = "https://app.coursedog.com/api/v1/cm/ucberkeley_peoplesoft"
CATALOG_ID = "IiU0X4phYTcf0MnvC8yj"
BATCH      = 100   # smaller batch to avoid 502s at high offsets

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Content-Type":    "application/json",
    "Accept":          "application/json",
    "Accept-Encoding": "identity",
    "Origin":          "https://undergraduate.catalog.berkeley.edu",
    "Referer":         "https://undergraduate.catalog.berkeley.edu/",
})

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(text))
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def fetch(url, method="POST", body=None, retries=5):
    """Fetch with exponential backoff. Pauses longer after high-offset requests."""
    for attempt in range(retries):
        try:
            if method == "POST":
                resp = SESSION.post(url, json=body or {}, timeout=45)
            else:
                resp = SESSION.get(url, timeout=45)
            if resp.status_code in (502, 503, 504):
                raise requests.HTTPError(f"{resp.status_code} Server Error")
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 2 ** (attempt + 1)   # 2, 4, 8, 16, 32s
            print(f"\n  [{attempt+1}/{retries}] {e} — retry in {wait}s")
            time.sleep(wait)


def paginate(url_template, id_map=None, collect_ids=False):
    """
    Generic paginator. Yields batches of course dicts.
    url_template should contain {skip} placeholder.
    """
    skip  = 0
    total = None

    while True:
        url  = url_template.format(skip=skip)
        data = fetch(url)

        if total is None:
            total = data.get("listLength", 0)

        yield data.get("data", [])

        skip += BATCH
        if skip >= (total or 0):
            break

        # Progressive throttle: slower at high offsets where 502s occur
        delay = 0.3 if skip < 10000 else 0.6 if skip < 20000 else 1.0
        time.sleep(delay)


# ── Build sisId → catalogCourseCode map ──────────────────────────────────────

def build_id_map():
    print("Building course ID map...")
    id_map = {}
    url_t  = f"{BASE}/courses/search/%24filters?catalogId={CATALOG_ID}&skip={{skip}}&limit={BATCH}"
    total_seen = 0

    for batch in paginate(url_t):
        for c in batch:
            sid  = c.get("sisId", "")
            code = c.get("customFields", {}).get("catalogCourseCode", "")
            if sid and code:
                id_map[sid] = code
        total_seen += len(batch)
        print(f"  {total_seen:,} scanned, {len(id_map):,} mapped...", end="\r")

    print(f"\n  ID map complete: {len(id_map):,} entries\n")
    return id_map


# ── Get all subject codes ─────────────────────────────────────────────────────

def get_subjects(id_map):
    """Try search-config first; fall back to extracting subjects from ID map scan."""
    try:
        url  = ("https://app.coursedog.com/api/v1/ca/ucberkeley_peoplesoft"
                "/search-configurations/pg1IysqngWHG3r5eBTAe")
        data = fetch(url, method="GET")
        subjects = {}
        for f in data.get("filters", []):
            if f.get("field") == "subjectCode" or f.get("id") == "subjectCode":
                for opt in f.get("options", []):
                    code  = opt.get("value", "")
                    label = opt.get("label", code)
                    m     = re.match(r"^[A-Z0-9 ]+ - (.+)$", label)
                    name  = m.group(1).strip() if m else label
                    if code:
                        subjects[code] = name
                break
        if subjects:
            return subjects
    except Exception:
        pass

    # Fallback: collect subjects during the same paginated scan used for id_map
    print("Deriving subjects from course list (fallback)...")
    subjects = {}
    url_t = f"{BASE}/courses/search/%24filters?catalogId={CATALOG_ID}&skip={{skip}}&limit={BATCH}"
    for batch in paginate(url_t):
        for c in batch:
            code = c.get("subjectCode", "")
            if code and code not in subjects:
                subjects[code] = code
    return subjects


# ── Prereq extraction ─────────────────────────────────────────────────────────

def extract_prereqs(requisites, id_map):
    if not requisites or not requisites.get("requisitesSimple"):
        return ""

    codes = []
    seen  = set()

    for group in requisites.get("requisitesSimple", []):
        if not group.get("showInCatalog", True):
            continue
        for rule in group.get("rules", []):
            condition = rule.get("condition", "")
            value     = rule.get("value", "")

            if condition == "freeformText":
                found = re.findall(r"\b([A-Z][A-Z0-9]{1,9}\s+\d+[A-Z0-9]*)\b", str(value))
                for c in [x.strip() for x in found]:
                    if c and c not in seen:
                        seen.add(c)
                        codes.append(c)

            elif isinstance(value, dict) and "values" in value:
                for entry in value.get("values", []):
                    for sid in entry.get("value", []):
                        code = id_map.get(str(sid), "")
                        if code and code not in seen:
                            seen.add(code)
                            codes.append(code)

    return ", ".join(codes)


# ── Scrape one subject ────────────────────────────────────────────────────────

def scrape_subject(subject_code, subject_name, id_map):
    courses = []
    url_t   = (f"{BASE}/courses/search/%24filters"
               f"?catalogId={CATALOG_ID}&skip={{skip}}&limit={BATCH}"
               f"&subjectCode={subject_code}")

    for batch in paginate(url_t):
        for c in batch:
            if c.get("status", "Active") != "Active":
                continue

            cf   = c.get("customFields", {})
            code = clean(cf.get("catalogCourseCode", ""))
            if not code:
                code = f"{c.get('subjectCode','')} {c.get('courseNumber','')}".strip()

            name        = clean(c.get("longName", "")) or clean(c.get("name", ""))
            description = clean(c.get("description", ""))
            prereqs     = extract_prereqs(c.get("requisites", {}), id_map)

            courses.append({
                "School Name":   "University of California, Berkeley",
                "Type":          "Public University",
                "Program Name":  subject_name,
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   name,
                "Description":   description,
                "Prerequisites": prereqs,
            })

    return courses


# ── Test ──────────────────────────────────────────────────────────────────────

def test():
    id_map = build_id_map()

    for code, name in [("COMPSCI", "Computer Science"), ("MATH", "Mathematics"), ("PHYSICS", "Physics")]:
        print(f"Scraping {code} ({name})...")
        courses = scrape_subject(code, name, id_map)
        print(f"  {len(courses)} courses")
        for c in courses[:4]:
            print(f"  {c['Course Code']:15s} | {c['Course Name'][:40]}")
            print(f"  {'':15s}   desc:    {c['Description'][:80]}")
            print(f"  {'':15s}   prereqs: {c['Prerequisites'] or '-'}")
        print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    id_map   = build_id_map()
    subjects = get_subjects(id_map)
    print(f"Found {len(subjects)} subjects\n")

    all_courses = []

    for i, (code, name) in enumerate(subjects.items(), 1):
        print(f"[{i:3d}/{len(subjects)}] {code} ({name})...", end=" ", flush=True)
        try:
            courses = scrape_subject(code, name, id_map)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
            time.sleep(0.3)
        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(3)

    with open("berkeley_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses):,} courses to berkeley_courses.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()