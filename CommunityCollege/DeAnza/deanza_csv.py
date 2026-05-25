"""
Community College of Aurora — Course Scraper → CSV
Catalog: https://ccaurora.smartcatalogiq.com/en/2024-2025/catalog/courses
System:  SmartCatalogIQ — static HTML, 3-level hierarchy:
         /courses → /SUBJECT → /NUMBER-GROUP → /COURSE

Strategy:
  1. Fetch /courses to get all subject URLs
  2. For each subject, fetch subject page to get number-group URLs
  3. For each number-group, fetch to get individual course URLs
  4. For each course, fetch detail page for code, name, description, prereqs

Run:
    python3 scrape_ccaurora.py --test    # first 3 subjects only
    python3 scrape_ccaurora.py           # full scrape
Output:
    ccaurora_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL     = "https://ccaurora.smartcatalogiq.com"
COURSES_URL  = "https://ccaurora.smartcatalogiq.com/en/2024-2025/catalog/courses"
OUTPUT       = "ccaurora_courses.csv"
SCHOOL_NAME  = "Community College of Aurora"
SCHOOL_TYPE  = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def fetch(url, retries=3):
    for attempt in range(retries):
        try:
            resp = SESSION.get(url, timeout=20)
            if resp.status_code == 200:
                return resp.text
            print(f"  HTTP {resp.status_code}: {url}")
            return None
        except Exception as e:
            if attempt == retries - 1:
                print(f"  ERROR: {e}")
            time.sleep(2 ** attempt)
    return None


def get_subject_urls():
    """Parse the main courses page for all subject URLs."""
    html = fetch(COURSES_URL)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        # Subject URLs: /en/2024-2025/catalog/courses/XXX-name-courses
        if re.match(r"^/en/2024-2025/catalog/courses/[^/]+-courses$", href) or \
           re.match(r"^/en/2024-2025/catalog/courses/[a-z]+-[^/]+$", href):
            full = BASE_URL + href if not href.startswith("http") else href
            if full not in seen:
                seen.add(full)
                name = clean(a.get_text())
                # Strip prefix code from name: "ACC - Accounting Courses" → "Accounting"
                name = re.sub(r"^[A-Z]+\s*-\s*", "", name)
                name = re.sub(r"\s+Courses?$", "", name).strip()
                urls.append((name, full))
    return urls


def get_course_urls_from_subject(subject_url):
    """
    Fetch subject page, collect number-group URLs,
    then fetch each group to get individual course URLs.
    """
    html = fetch(subject_url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")

    # Number-group links: /en/2024-2025/catalog/courses/SUBJECT/1000
    group_urls = set()
    course_urls = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        # Match number-group pages (ends in /1000, /2000, etc.)
        if re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+$", href):
            group_urls.add(BASE_URL + href)
        # Also catch direct course links at this level
        elif re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+/[^/]+$", href):
            full = BASE_URL + href
            if full not in seen:
                seen.add(full)
                course_urls.append(full)

    # Fetch each number-group page to get course links
    for group_url in sorted(group_urls):
        html2 = fetch(group_url)
        if not html2:
            continue
        soup2 = BeautifulSoup(html2, "html.parser")
        for a in soup2.find_all("a", href=True):
            href = a["href"]
            if re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+/[^/]+$", href):
                full = BASE_URL + href
                if full not in seen:
                    seen.add(full)
                    course_urls.append(full)
        time.sleep(0.3)

    return course_urls


def parse_course_detail(url, subject_name):
    """Fetch a course detail page and extract all fields."""
    html = fetch(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    # Remove nav/header/footer
    for tag in soup.select("nav, header, footer, .page-nav, #toc"):
        tag.decompose()

    # Find main content area
    main = soup.select_one("#middle, #main-content, main, .main-content") or soup.body

    # Course title is in h1 — SmartCatalogIQ format: "ACC 1015"
    # Course name is usually an h2 or the next heading after h1
    h1 = main.find("h1") if main else None
    code = clean(h1.get_text()) if h1 else ""

    # Name: h2 after h1, or title contains "name - code"
    name = ""
    if h1:
        nxt = h1.find_next_sibling()
        while nxt:
            t = clean(nxt.get_text()) if hasattr(nxt, "get_text") else ""
            if t and nxt.name in ["h2", "h3", "p"] and len(t) > 3:
                # Skip credit/hour lines
                if not re.match(r"^\d+(\.\d+)?\s+(Credit|Hour|Unit)", t, re.IGNORECASE):
                    name = t
                    break
            nxt = nxt.find_next_sibling()

    # Fallback: get name from page title "Community College of Aurora - ACC1015"
    if not name:
        title = soup.title.string if soup.title else ""
        # Title is just the code — not helpful for name

    # Description: longest paragraph in main content
    description = ""
    prereqs     = ""

    if main:
        paras = main.find_all("p")
        for p in paras:
            t = clean(p.get_text())
            if len(t) > 30:
                description = t
                break

        # Also look for labeled sections
        for el in main.find_all(["p", "div", "span"]):
            t = clean(el.get_text())
            if re.match(r"\bPrerequisite[s]?\b", t, re.IGNORECASE):
                # Extract prereq codes
                codes = re.findall(r"\b([A-Z]{2,5}\s*\d{3,4}[A-Z]?)\b", t)
                if codes:
                    prereqs = ", ".join(codes)
                elif ":" in t:
                    prereqs = clean(t.split(":", 1)[1])
                break

    # If description contains prereq, split it
    if not prereqs and description:
        m = re.split(r"\bPrerequisite[s]?\s*:", description, maxsplit=1, flags=re.IGNORECASE)
        if len(m) > 1:
            prereq_raw = m[1].split(".")[0]
            codes = re.findall(r"\b([A-Z]{2,5}\s*\d{3,4}[A-Z]?)\b", prereq_raw)
            prereqs = ", ".join(codes) if codes else clean(prereq_raw[:200])
            description = clean(m[0])

    # Use meta-description as fallback
    if not description:
        meta = soup.find("meta", {"name": "description"})
        if meta and meta.get("content"):
            description = clean(meta["content"])

    if not code:
        return None

    return {
        "School Name":   SCHOOL_NAME,
        "Type":          SCHOOL_TYPE,
        "Program Name":  subject_name,
        "Credential":    "",
        "Course Code":   code,
        "Course Name":   name,
        "Description":   description,
        "Prerequisites": prereqs,
        "url":           url,
    }


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Catalog: {COURSES_URL}\n")

    print("Getting subject list...")
    subjects = get_subject_urls()
    print(f"Found {len(subjects)} subjects\n")

    if test_mode:
        subjects = subjects[:3]
        print(f"TEST MODE — subjects: {[s[0] for s in subjects]}\n")

    all_courses = []
    seen_codes  = set()

    for i, (subject_name, subject_url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {subject_name}...", end=" ", flush=True)

        course_urls = get_course_urls_from_subject(subject_url)
        print(f"{len(course_urls)} courses found", end=" ", flush=True)

        subject_courses = 0
        for curl in course_urls:
            result = parse_course_detail(curl, subject_name)
            if result and result["Course Code"] not in seen_codes:
                seen_codes.add(result["Course Code"])
                # Remove internal url field before saving
                row = {k: v for k, v in result.items() if k in FIELDNAMES}
                all_courses.append(row)
                subject_courses += 1
            time.sleep(0.25)

        print(f"→ {subject_courses} parsed")

        if test_mode and all_courses:
            for c in all_courses[-min(3, subject_courses):]:
                print(f"    {c['Course Code']:12s} | {c['Course Name'][:40]}")
                print(f"    desc:    {c['Description'][:80]}")
                print(f"    prereqs: {c['Prerequisites'] or '-'}")

        time.sleep(0.5)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\nDone! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)