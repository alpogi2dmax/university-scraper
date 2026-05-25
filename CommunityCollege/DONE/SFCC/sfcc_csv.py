"""
Santa Fe Community College (NM) — Course Scraper → CSV
Catalog: https://catalog.sfcc.edu/
System:  Acalog, catoid=4, navoid=130

Run:
    python3 scrape_sfcc.py --test    # 2 pages only
    python3 scrape_sfcc.py           # full scrape
Output:
    sfcc_courses.csv
"""

import requests, csv, re, sys, time
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.sfcc.edu"
CATOID      = "4"
NAVOID      = "130"
LIST_URL    = f"{BASE_URL}/content.php"
DETAIL_URL  = f"{BASE_URL}/preview_course_nopop.php"
OUTPUT      = "sfcc_courses.csv"
SCHOOL_NAME = "Santa Fe Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.sfcc.edu/"

FIELDNAMES  = ["School Name","Type","Program Name","Credential",
               "Course Code","Course Name","Description","Prerequisites"]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"})


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|Credit|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""

def get_pages():
    params = {"catoid": CATOID, "navoid": NAVOID,
              "filter[item_type]": "3", "filter[only_active]": "1",
              "filter[3][]": "1", "filter[cpage]": "1"}
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    links = soup.find_all("a", href=lambda h: h and "preview_course_nopop" in h)
    print(f"  Links on page 1: {len(links)}")
    if links: print(f"  Sample: {links[0].get_text()[:60]}")

    pages = []
    for a in soup.find_all("a", href=True):
        for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
            mm = re.search(pat, a["href"])
            if mm: pages.append(int(mm.group(1)))
    last = max(pages) if pages else 1

    if last == 1 and links:
        pg = 2
        while pg <= 50:
            r2 = SESSION.get(LIST_URL, params={**params, "filter[cpage]": str(pg)}, timeout=20)
            l2 = BeautifulSoup(r2.text, "html.parser").find_all(
                "a", href=lambda h: h and "preview_course_nopop" in h)
            if len(l2) < 5: break
            last = pg; print(f"  Links on page {pg}: {len(l2)}"); pg += 1; time.sleep(0.3)
    return last

def get_course_links(page_num):
    params = {"catoid": CATOID, "navoid": NAVOID,
              "filter[item_type]": "3", "filter[only_active]": "1",
              "filter[3][]": "1", "filter[cpage]": str(page_num)}
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    entries = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "preview_course_nopop.php" in href and f"catoid={CATOID}" in href:
            mm = re.search(r"coid=(\d+)", href)
            if mm: entries.append((clean(a.get_text()), mm.group(1)))
    return entries

def fetch_detail(coid):
    try:
        r    = SESSION.get(DETAIL_URL, params={"catoid": CATOID, "coid": coid}, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")

        title_el = soup.find("h1", id="course_preview_title")
        title    = clean(title_el.get_text()) if title_el else ""
        mm = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
        if not mm: mm = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s+(.+)", title)
        if mm:
            code = clean(mm.group(1))
            name = clean(mm.group(2).rstrip(". "))
        else:
            code, name = "", title

        code    = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2", code)
        program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

        desc = prereqs = ""
        block = soup.select_one("td.block_content")
        if block:
            full = clean(block.get_text(" "))
            # SFCC: "Credits: 3 [Previously offered as: X] Description"
            # Strip "Credits: N" prefix first
            stripped = re.sub(
                r"^.*?Credits?\s*:\s*[\d\.\-]+\s*",
                "", full, flags=re.IGNORECASE
            ).strip()
            # Fallback: standard "N credit hours"
            if len(stripped) >= len(full.strip()) - 5:
                stripped = re.sub(
                    r"^.*?\d+(?:\.\d+)?\s+credit(?:s|\s+hours?)?\s*",
                    "", full, flags=re.IGNORECASE
                ).strip()
            # Strip "[Previously offered as: ...]" prefix
            stripped = re.sub(
                r"^\[?Previously offered as[^\]]*\]\s*",
                "", stripped, flags=re.IGNORECASE
            ).strip()
            stripped = re.sub(
                r"^\(?Previously offered as[^)]*\)\s*",
                "", stripped, flags=re.IGNORECASE
            ).strip()
            # Strip "{Previously offered as: ...}" prefix
            stripped = re.sub(
                r"^\{Previously offered as[^}]*\}\s*",
                "", stripped, flags=re.IGNORECASE
            ).strip()
            # Fallback: strip up to code+name
            if len(stripped) >= len(full.strip()) - 5 and code and name:
                code_m = re.search(re.escape(code), full, flags=re.IGNORECASE)
                if code_m:
                    after = full[code_m.end():].lstrip(" -\u2013")
                    best  = 0
                    for n in range(min(len(name.split()), 6), 0, -1):
                        chunk = " ".join(name.split()[:n])
                        nm    = re.search(re.escape(chunk), after, flags=re.IGNORECASE)
                        if nm: best = nm.end(); break
                    stripped = after[best:].strip()
                    stripped = re.sub(r"^[A-Z]{1,3}\b\s+", "", stripped).strip()
            stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
            prereqs  = extract_prereqs(stripped)
            desc     = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", stripped,
                                maxsplit=1, flags=re.IGNORECASE)[0] if prereqs else stripped
            desc     = clean(desc)
        return code, name, program, desc, prereqs
    except Exception:
        return "", "", "General", "", ""


def main():
    test_mode = "--test" in sys.argv
    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}  navoid={NAVOID}")
    if test_mode: print("Mode:    TEST (2 pages)")
    print("="*60+"\n")

    print("Step 1: Finding total pages...")
    last_page = get_pages()
    print(f"  Total pages: {last_page}\n")
    if test_mode: last_page = min(last_page, 2)

    print(f"Step 2: Collecting links ({last_page} pages)...")
    all_entries, seen = [], set()
    for pg in range(1, last_page + 1):
        print(f"  Page {pg}/{last_page}...", end=" ", flush=True)
        entries = get_course_links(pg)
        new = 0
        for nm, coid in entries:
            if coid not in seen:
                seen.add(coid); all_entries.append((nm, coid)); new += 1
        print(f"{new} new (total {len(all_entries)})")
        time.sleep(0.4)

    if not all_entries:
        print("✗ No courses found."); return

    print(f"\nStep 3: Fetching {len(all_entries)} details...")
    rows = []
    for i, (lname, coid) in enumerate(all_entries, 1):
        print(f"  [{i:4d}/{len(all_entries)}] coid={coid:6s}", end=" ", flush=True)
        code, name, program, desc, prereqs = fetch_detail(coid)
        if not code:
            mm = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", lname)
            if mm:
                code    = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2", clean(mm.group(1)))
                name    = clean(mm.group(2))
                program = re.match(r"([A-Z]+)", code).group(1) if code else "General"
        print(f"{code:12s} | {(desc[:28]+'...') if desc else 'no desc'}")
        rows.append({"School Name": SCHOOL_NAME, "Type": SCHOOL_TYPE,
                     "Program Name": program or "General", "Credential": "",
                     "Course Code": code, "Course Name": name or lname,
                     "Description": desc, "Prerequisites": prereqs})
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
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:18]:18s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")

if __name__ == "__main__":
    main()