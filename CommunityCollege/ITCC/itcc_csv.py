"""
Ivy Tech Community College — Course Scraper → CSV
Catalog: https://catalog.ivytech.edu/content.php?catoid=5&navoid=512
System:  Acalog (Modern Campus Catalog)

Strategy:
  1. Paginate content.php?catoid=5&navoid=512&filter[cpage]=N (23 pages)
  2. Collect all course links → preview_course_nopop.php?catoid=5&coid=XXXX
  3. Fetch each detail page: parse name, program, description, prerequisites

Run:
    python3 scrape_ivytech.py --test    # pages 1-2 only (~100 courses)
    python3 scrape_ivytech.py           # full scrape (23 pages)
Output:
    ivytech_courses.csv
"""

import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE        = "https://catalog.ivytech.edu"
LIST_URL    = f"{BASE}/content.php?catoid=5&navoid=512&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]="
DETAIL_URL  = f"{BASE}/preview_course_nopop.php?catoid=5&coid="
OUTPUT      = "ivytech_courses.csv"
SCHOOL_NAME = "Ivy Tech Community College"
SCHOOL_TYPE = "Community College"
TOTAL_PAGES = 23

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": BASE,
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def get_soup(url, retries=3):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt + 1)
            else:
                raise


def extract_prereq_codes(text):
    """Extract course codes from prereq prose."""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_course_links(page_num):
    """Fetch one listing page and return list of (coid, code, name) tuples."""
    soup = get_soup(LIST_URL + str(page_num))
    courses = []
    for a in soup.select("a[href*='preview_course_nopop.php']"):
        href = a.get("href", "")
        m = re.search(r"coid=(\d+)", href)
        if not m:
            continue
        coid = m.group(1)
        text = clean(a.get_text())
        # "ACCT 101 - Financial Accounting"
        cm = re.match(r"^([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\s*[-–]\s*(.+)$", text)
        if cm:
            code = cm.group(1).strip()
            name = cm.group(2).strip()
            courses.append((coid, code, name))
    return courses


def scrape_detail(coid, code, name):
    """Fetch detail page and return (program, description, prerequisites)."""
    try:
        soup = get_soup(DETAIL_URL + coid)
    except Exception as e:
        print(f"\n  ERROR {code}: {e}")
        return "", "", ""

    # Remove nav noise
    for tag in soup.select("nav, header, .primary-nav, script, style, footer"):
        tag.decompose()

    text = soup.get_text("\n")
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    program      = ""
    description  = ""
    prereq_raw   = ""

    # Find PROGRAM line
    for line in lines:
        if re.match(r"^PROGRAM:\s*", line, re.IGNORECASE):
            program = clean(re.sub(r"^PROGRAM:\s*", "", line, flags=re.IGNORECASE))
            break

    # Find PREREQUISITES block
    for i, line in enumerate(lines):
        if re.match(r"^PREREQUISITES?:\s*", line, re.IGNORECASE):
            raw = re.sub(r"^PREREQUISITES?:\s*", "", line, flags=re.IGNORECASE)
            prereq_lines = [raw] if raw else []
            j = i + 1
            while j < len(lines):
                if re.match(r"^(PROGRAM|CREDIT HOURS|LECTURE HOURS|DATE OF|MAJOR COURSE|COURSE CONTENT)", lines[j], re.IGNORECASE):
                    break
                prereq_lines.append(lines[j])
                j += 1
            prereq_raw = " ".join(prereq_lines)
            break

    # Find description — the prose paragraph after all metadata
    # It appears after DATE OF LAST REVISION line
    stop_patterns = re.compile(
        r"^(MAJOR COURSE LEARNING|COURSE CONTENT|Course Addendum|Back to Top|Print-Friendly|All catalogs)",
        re.IGNORECASE
    )
    metadata_patterns = re.compile(
        r"^(PROGRAM:|CREDIT HOURS|LECTURE HOURS|DATE OF LAST REVISION|PREREQUISITES?:|COREQUISITES?:|\d{4}-\d{4} Catalog|Select a Catalog|Catalog Navigation|Catalog Home|HELP\b)",
        re.IGNORECASE
    )

    # Find the index of DATE OF LAST REVISION — description follows it
    date_idx = None
    for i, line in enumerate(lines):
        if re.match(r"^DATE OF LAST REVISION", line, re.IGNORECASE):
            date_idx = i
            break

    if date_idx is not None:
        desc_lines = []
        for line in lines[date_idx + 1:]:
            if stop_patterns.match(line):
                break
            if metadata_patterns.match(line):
                continue
            # Skip very short lines or lines that look like nav
            if len(line) < 10:
                continue
            desc_lines.append(line)
            # Stop after first meaningful paragraph (avoid pulling in objectives list)
            if len(" ".join(desc_lines)) > 100 and line.endswith("."):
                break
        description = clean(" ".join(desc_lines))

    prereqs = extract_prereq_codes(prereq_raw)
    return program, description, prereqs


def print_sample(rows, n=6):
    sample = [r for r in rows if r["Description"]][:n]
    if not sample:
        sample = rows[:n]
    print(f"\n{'─'*72}")
    print(f"  Sample ({len(sample)} courses):")
    print(f"{'─'*72}")
    for r in sample:
        print(f"  [{r['Course Code']}] {r['Course Name']}")
        print(f"    program:  {r['Program Name']}")
        print(f"    prereqs:  {r['Prerequisites'] or '—'}")
        print(f"    desc:     {r['Description'][:110] or '—'}")
        print()


def main(test_mode=False):
    pages = 2 if test_mode else TOTAL_PAGES
    label = f"TEST MODE — pages 1-{pages}" if test_mode else f"full scrape ({TOTAL_PAGES} pages)"
    print(f"Ivy Tech Community College Scraper — {label}\n")

    # Collect all course links
    all_courses = []
    seen_coids = set()
    for page in range(1, pages + 1):
        print(f"  Index page {page}/{pages}...", end=" ", flush=True)
        links = get_course_links(page)
        new = [(c, code, name) for c, code, name in links if c not in seen_coids]
        for c, _, _ in new:
            seen_coids.add(c)
        all_courses.extend(new)
        print(f"{len(new)} courses")
        time.sleep(0.5)

    print(f"\nTotal courses found: {len(all_courses)}")
    print("Fetching detail pages...\n")

    rows = []
    total = len(all_courses)
    for i, (coid, code, name) in enumerate(all_courses, 1):
        print(f"[{i:4d}/{total}] {code:15s}", end=" ... ", flush=True)
        program, description, prereqs = scrape_detail(coid, code, name)
        print(f"{'ok' if description else 'no desc'}")

        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  program or code.split()[0],  # fallback to prefix
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   description,
            "Prerequisites": prereqs,
        })
        time.sleep(0.4)

    print(f"\nTotal: {len(rows)} courses")

    if test_mode:
        print_sample(rows)
        print("TEST COMPLETE — no CSV written.\nRun without --test to do the full scrape.")
    else:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
        print_sample(rows)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)