"""
Mitchell Technical College — Course Scraper → CSV
Catalog: https://mitchelltech.smartcatalogiq.com/en/2022-2024/catalog-and-student-handbook/courses
System:  SmartCatalogIQ

Structure:
  /courses → subjects list
  /courses/acct-accounting → group pages (100, 200)
  /courses/acct-accounting/100 → course links (acct-110, acct-111)
  /courses/acct-accounting/100/acct-110 → course detail in div#main

Run:
    python3 scrape_mitchelltech.py --test    # first 3 subjects
    python3 scrape_mitchelltech.py           # full scrape
Output:
    mitchelltech_courses.csv
"""

import requests, csv, re, sys, time
from bs4 import BeautifulSoup

BASE_URL     = "https://mitchelltech.smartcatalogiq.com"
COURSES_URL  = f"{BASE_URL}/en/2022-2024/catalog-and-student-handbook/courses"
OUTPUT       = "mitchelltech_courses.csv"
SCHOOL_NAME  = "Mitchell Technical College"
SCHOOL_TYPE  = "Technical College"
CATALOG_URL  = COURSES_URL

FIELDNAMES   = ["School Name","Type","Program Name","Credential",
                "Course Code","Course Name","Description","Prerequisites"]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"})


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""


def get_subjects():
    r    = SESSION.get(COURSES_URL, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    subjects = []
    seen     = set()
    prefix   = COURSES_URL + "/"
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("http"): href = BASE_URL + href
        if not href.startswith(prefix): continue
        # One level below /courses/
        rel = href[len(prefix):]
        if "/" in rel: continue  # skip deeper links
        if href in seen: continue
        seen.add(href)
        txt  = clean(a.get_text())
        prog = txt.split(" - ", 1)[1].strip() if " - " in txt else txt
        code = txt.split(" - ")[0].strip()
        subjects.append({"name": prog, "code": code, "url": href})
    return subjects


def get_group_pages(subject_url):
    """Get number-group page URLs (100, 200) under a subject."""
    r    = SESSION.get(subject_url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    pages = []
    seen  = set()
    prefix = subject_url + "/"
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("http"): href = BASE_URL + href
        if not href.startswith(prefix): continue
        rel = href[len(prefix):]
        if "/" in rel: continue
        if href in seen: continue
        seen.add(href)
        pages.append(href)
    return pages


def get_course_urls(group_url):
    """Get individual course URLs from a group page, deduped."""
    r    = SESSION.get(group_url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    urls = []
    seen = set()
    prefix = group_url + "/"
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("http"): href = BASE_URL + href
        if not href.startswith(prefix): continue
        if href in seen: continue
        seen.add(href)
        urls.append(href)
    return urls


def fetch_course(url, subject_code, subject_name):
    try:
        r    = SESSION.get(url, timeout=20)
        soup = BeautifulSoup(r.text, "html.parser")

        # Course content in div#main
        main = soup.find("div", id="main")
        if not main:
            return subject_code, "", "", ""

        h1    = main.find("h1")
        title = clean(h1.get_text()) if h1 else ""

        # Parse "ACCT 110 Principles of Accounting I" (no separator — space after code)
        mm = re.match(r"([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\s+(.+)", title)
        if mm:
            code = clean(mm.group(1))
            name = clean(mm.group(2).rstrip(". "))
        else:
            code = subject_code
            name = title

        # Description: paragraphs in div#main after h1
        desc = prereqs = ""
        paras = []
        for el in main.find_all("p"):
            txt = clean(el.get_text())
            if len(txt) < 15: continue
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

        # Also check div text directly (some courses use divs not p)
        if not desc:
            txt = clean(main.get_text())
            # Strip everything up to and including the title
            if title in txt:
                txt = txt[txt.index(title) + len(title):].strip()
            prereqs = extract_prereqs(txt)
            if prereqs:
                desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", txt,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)
            else:
                desc = clean(txt[:500])

        return code, name, desc, prereqs
    except Exception:
        return subject_code, "", "", ""


def main():
    test_mode = "--test" in sys.argv
    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    if test_mode: print("Mode:    TEST (3 subjects)")
    print("="*60+"\n")

    print("Step 1: Getting subject list...")
    subjects = get_subjects()
    print(f"  Found {len(subjects)} subjects")
    for s in subjects[:5]:
        print(f"    {s['code']:10s} → {s['name']}")
    print()

    if test_mode:
        subjects = subjects[:3]

    print("Step 2: Collecting course URLs...")
    all_courses = []
    seen_urls   = set()
    for subj in subjects:
        groups = get_group_pages(subj["url"])
        count  = 0
        for group_url in groups:
            course_urls = get_course_urls(group_url)
            for url in course_urls:
                if url not in seen_urls:
                    seen_urls.add(url)
                    all_courses.append({"url": url, "program": subj["name"], "code": subj["code"]})
                    count += 1
            time.sleep(0.2)
        print(f"  {subj['name']:40s} {count} courses (total {len(all_courses)})")
        time.sleep(0.2)

    print(f"\n  Total: {len(all_courses)} unique course pages\n")

    print(f"Step 3: Fetching {len(all_courses)} details...")
    rows = []
    for i, entry in enumerate(all_courses, 1):
        print(f"  [{i:4d}/{len(all_courses)}]", end=" ", flush=True)
        code, name, desc, prereqs = fetch_course(entry["url"], entry["code"], entry["program"])
        print(f"{code:12s} | {(desc[:30]+'...') if desc else 'no desc'}")
        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  entry["program"],
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   desc,
            "Prerequisites": prereqs,
        })
        time.sleep(0.25)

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