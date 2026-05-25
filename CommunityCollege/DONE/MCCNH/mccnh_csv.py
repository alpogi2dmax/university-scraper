"""
Manchester Community College (NH) — Course Scraper → CSV
Catalog: https://catalog.mccnh.edu/
System:  Drupal 11 + Clean Catalog

Strategy:
  1. Fetch all programs from Drupal JSON API (paginated)
  2. For each program page, extract all course links
  3. Fetch each course detail page for description + prereqs

Run:
    python3 scrape_mccnh.py --test    # first 3 programs only
    python3 scrape_mccnh.py           # full scrape
Output:
    mccnh_courses.csv
"""

import requests, csv, re, sys, time
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.mccnh.edu"
OUTPUT      = "mccnh_courses.csv"
SCHOOL_NAME = "Manchester Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.mccnh.edu/"

FIELDNAMES  = ["School Name","Type","Program Name","Credential",
               "Course Code","Course Name","Description","Prerequisites"]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"})

NAV_SKIP = {"Catalog Home","Degrees & Certificates","Courses","Course Schedule",
            "Personnel","Home","Sitemap","Title IX Resources","Course Registration",
            "Social Media Directory","Staff Login"}

SKIP_TEXT = {"skip to main","main navigation","catalog home","download as pdf",
             "theory hours","lab hours","credits","instagram","facebook","youtube",
             "social media","manchester community college","program ","breadcrumb",
             "clean catalog","title ix","sitemap","1066 front street",
             "603) 206-8000","course catalog software","user account"}


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}\d{3,4}[A-Z]?M?)\b", pre)
        if not codes:
            codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        seen, unique = set(), []
        for c in codes:
            cc = clean(c)
            if cc not in seen: seen.add(cc); unique.append(cc)
        return ", ".join(unique) if unique else ""
    return ""


def get_all_programs():
    """Fetch all program name+slug pairs from Drupal JSON API."""
    programs = []
    url = f"{BASE_URL}/jsonapi/taxonomy_term/programs"
    while url:
        r    = SESSION.get(url, timeout=20)
        data = r.json()
        for p in data.get("data", []):
            attrs = p.get("attributes", {})
            name  = attrs.get("name", "")
            slug  = (attrs.get("field_slug") or
                     attrs.get("path", {}).get("alias") or "")
            if name and slug:
                programs.append({"name": name, "slug": slug})
        nxt = data.get("links", {}).get("next", {})
        url = nxt.get("href") if isinstance(nxt, dict) else None
        time.sleep(0.3)
    return programs


def get_program_courses(slug):
    """Fetch all course links from a program page."""
    url  = BASE_URL + slug
    r    = SESSION.get(url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")

    entries = []
    seen    = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        txt  = clean(a.get_text())
        # Course code links: "ACCT100M" (standalone code)
        if re.match(r"^[A-Z]{2,6}\d{3,4}[A-Z]?M?$", txt):
            full_url = BASE_URL + href if href.startswith("/") else href
            if full_url not in seen:
                seen.add(full_url)
                entries.append({"url": full_url, "code": txt})
        # Or "ACCT100M: Title" format — parse code from it
        elif re.match(r"^[A-Z]{2,6}\d{3,4}[A-Z]?M?\s*:", txt):
            code = txt.split(":")[0].strip()
            full_url = BASE_URL + href if href.startswith("/") else href
            if full_url not in seen:
                seen.add(full_url)
                entries.append({"url": full_url, "code": code})
    return entries


def fetch_detail(url):
    """Fetch course detail — name, description, prereqs."""
    try:
        r    = SESSION.get(url, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")

        # Name from span.field--name-field-item or h1
        name_el = soup.select_one("span.field--name-field-item")
        name    = clean(name_el.get_text()) if name_el else ""
        if not name:
            h1 = soup.find("h1")
            if h1:
                h1_txt = clean(h1.get_text())
                if ":" in h1_txt:
                    name = h1_txt.split(":", 1)[1].strip()

        # Description from <p> tags
        desc = prereqs = ""
        paras = []
        for el in soup.find_all("p"):
            txt = clean(el.get_text())
            if len(txt) < 20: continue
            if any(s in txt.lower() for s in SKIP_TEXT): continue
            paras.append(txt)

        if paras:
            full    = " ".join(paras)
            prereqs = extract_prereqs(full)
            if prereqs:
                desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", full,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)
            else:
                desc = clean(full)
            desc = re.split(r"\s*\bNote\s*:", desc, maxsplit=1, flags=re.IGNORECASE)[0].strip()
            # Strip "Prerequisite: None" trailing
            desc = re.sub(r"\s*Prerequisite\s*[:\-]?\s*None\.?\s*$", "", desc,
                          flags=re.IGNORECASE).strip()

        return name, desc, prereqs
    except Exception:
        return "", "", ""


def main():
    test_mode = "--test" in sys.argv
    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    if test_mode: print("Mode:    TEST (3 programs)")
    print("="*60+"\n")

    print("Step 1: Fetching all programs from JSON API...")
    programs = get_all_programs()
    print(f"  Found {len(programs)} programs")
    for p in programs[:5]: print(f"    {p['name']} -> {p['slug']}")
    print()

    if test_mode:
        programs = programs[:3]

    print(f"Step 2: Collecting course links from {len(programs)} program pages...")
    all_entries = []
    seen_urls   = set()
    for prog in programs:
        courses = get_program_courses(prog["slug"])
        new = 0
        for c in courses:
            if c["url"] not in seen_urls:
                seen_urls.add(c["url"])
                all_entries.append({**c, "program": prog["name"]})
                new += 1
        print(f"  {prog['name']:40s} {new} courses (total {len(all_entries)})")
        time.sleep(0.3)

    print(f"\nTotal unique courses: {len(all_entries)}\n")

    if not all_entries:
        print("✗ No courses found."); return

    print(f"Step 3: Fetching {len(all_entries)} detail pages...")
    rows = []
    for i, entry in enumerate(all_entries, 1):
        print(f"  [{i:4d}/{len(all_entries)}] {entry['code']:12s}", end=" ", flush=True)
        name, desc, prereqs = fetch_detail(entry["url"])
        print(f"| {(desc[:35]+'...') if desc else 'no desc'}")
        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  entry["program"],
            "Credential":    "",
            "Course Code":   entry["code"],
            "Course Name":   name,
            "Description":   desc,
            "Prerequisites": prereqs,
        })
        time.sleep(0.3)

    print(f"\n{'='*60}\nTotal: {len(rows)} courses")
    if rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader(); w.writerows(rows)
        print(f"Saved → {OUTPUT}")
    elif rows:
        print("\nSample:")
        for r in rows[:5]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:20]:20s} | {r['Course Name'][:35]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")

if __name__ == "__main__":
    main()