"""
University of South Carolina — Course Scraper to CSV
Catalog: https://academicbulletins.sc.edu/undergraduate/course-descriptions/
System:  Courseleaf/Modern Campus — one page per subject dept

Subject URL format:
  https://academicbulletins.sc.edu/undergraduate/course-descriptions/acct/

Expected course HTML (Courseleaf standard):
  <div class="courseblock">
    <h2 class="courseblocktitle">ACCT 225. Survey of Accounting. 3 Credit Hours.</h2>
    <p class="courseblockdesc">Description text. Prerequisite: ...</p>
  </div>

Run:
    pip install requests beautifulsoup4
    python scrape_usc.py
Output:
    usc_courses.csv
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE      = "https://academicbulletins.sc.edu"
INDEX_URL = f"{BASE}/undergraduate/course-descriptions/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = text.replace("\u200b", "").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    """Extract course codes like 'ACCT 222', 'CSCE 145' from prereq text."""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── Index scraping ────────────────────────────────────────────────────────────

def get_subject_urls():
    """
    Scrape the index page for all subject URLs.
    Links look like:
      <a href="/undergraduate/course-descriptions/acct/">Accounting (ACCT)</a>
    Returns [(dept_name, dept_code, url), ...]
    e.g. ("Accounting", "ACCT", "https://academicbulletins.sc.edu/.../acct/")
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.find_all("a", href=re.compile(r"/undergraduate/course-descriptions/[^/]+/$")):
        href = a["href"]
        if href.rstrip("/").endswith("course-descriptions"):
            continue
        full_url = BASE + href if href.startswith("/") else href
        label = clean(a.get_text())
        # Parse "Accounting (ACCT)" → name="Accounting", code="ACCT"
        m = re.match(r"^(.+?)\s+\(([A-Z]{2,6})\)\s*$", label)
        if m:
            dept_name = clean(m.group(1))
            dept_code = clean(m.group(2))
        else:
            dept_name = label
            dept_code = ""

        if full_url not in seen:
            seen.add(full_url)
            subjects.append((dept_name, dept_code, full_url))

    return subjects


# ── Subject page scraping ─────────────────────────────────────────────────────

def scrape_subject(dept_name, dept_code, url):
    """
    USC Courseleaf structure per courseblock:
      div.courseblockextra  → description
      div.section > div.section__content → prerequisites
        <strong>Prerequisites:</strong> or <strong>Prerequisite or Corequisite:</strong>
        followed by <a class="bubblelink code" href="/search/?P=CSCE%20145">
    """
    try:
        resp = SESSION.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    courses = []

    blocks = soup.find_all("div", class_="courseblock")
    if not blocks:
        print(f"  No courseblocks found at {url}")
        return []

    for block in blocks:
        # --- Code ---
        code_tag = block.find("span", class_=re.compile(r"detail-code"))
        code = clean(code_tag.get_text()) if code_tag else ""
        if not code:
            continue

        # --- Name --- strip leading "- "
        name_tag = block.find("span", class_=re.compile(r"detail-title"))
        name = clean(name_tag.get_text()).lstrip("-").strip() if name_tag else ""

        # --- Description: first courseblockextra (skip Carolina Core lines) ---
        desc_parts = []
        for extra in block.find_all("div", class_="courseblockextra"):
            text = clean(extra.get_text(" "))
            # Skip metadata lines like "Carolina Core: ARP"
            if re.match(r"^(Carolina Core|Cross-listed|Note:|Credit)", text):
                continue
            if text:
                desc_parts.append(text)
        description = clean(" ".join(desc_parts))

        # --- Prerequisites: div.section > div.section__content bubblelinks ---
        prereq_codes = []
        for section in block.find_all("div", class_="section"):
            content = section.find("div", class_="section__content")
            if not content:
                continue
            # Confirm it's a prereq section via the <strong> label
            label = content.find("strong")
            if not label:
                continue
            label_text = clean(label.get_text())
            if not re.search(r"[Pp]rerequisite|[Cc]orequisite", label_text):
                continue
            # Extract codes from bubblelink hrefs
            for a in content.find_all("a", class_="bubblelink"):
                href = a.get("href", "")
                m = re.search(r"[?&]P=([^&]+)", href)
                if m:
                    from urllib.parse import unquote
                    c = clean(unquote(m.group(1)))
                    if c and c != code and c not in prereq_codes:
                        prereq_codes.append(c)

        prereqs = ", ".join(prereq_codes)
        courses.append(_make_row(dept_name, code, name, description, prereqs))

    return courses


def _make_row(dept_name, code, name, description, prereqs):
    return {
        "School Name":  "University of South Carolina",
        "Type":         "Public University",
        "Program Name": dept_name,
        "Credential":   "",
        "Course Code":  code,
        "Course Name":  name,
        "Description":  description,
        "Prerequisites": prereqs,
    }


# ── Debug ─────────────────────────────────────────────────────────────────────

def debug_html():
    """Show raw courseblockextra HTML for CSCE courses that contain prereq text."""
    url  = f"{BASE}/undergraduate/course-descriptions/csce/"
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    blocks = soup.find_all("div", class_="courseblock")
    print(f"Found {len(blocks)} courseblocks\n")

    shown = 0
    for block in blocks:
        full_text = block.get_text(" ")
        if "rereq" not in full_text:
            continue
        code_tag = block.find("span", class_=re.compile(r"detail-code"))
        code = clean(code_tag.get_text()) if code_tag else "?"
        print(f"=== {code} ===")
        # Print ALL child divs raw HTML
        for div in block.find_all("div"):
            print(f"  div.class={div.get('class')} | HTML: {str(div)[:300]}")
        print()
        shown += 1
        if shown >= 4:
            break


# ── Test ──────────────────────────────────────────────────────────────────────

def test():
    """Scrape 2 subjects and print first 3 courses with and without prereqs."""
    print("Fetching subject URLs...")
    subjects = get_subject_urls()
    print(f"Found {len(subjects)} subjects\n")

    test_subjects = [s for s in subjects if s[1] in ("ACCT", "CSCE")][:2]
    for dept_name, dept_code, url in test_subjects:
        print(f"=== {dept_code} - {dept_name} ===")
        courses = scrape_subject(dept_name, dept_code, url)
        print(f"  Total: {len(courses)} courses")
        with_p    = [c for c in courses if c["Prerequisites"]][:3]
        without_p = [c for c in courses if not c["Prerequisites"]][:2]
        print("  -- With prereqs --")
        for c in with_p:
            print(f"    {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | {c['Prerequisites']}")
        print("  -- Without prereqs --")
        for c in without_p:
            print(f"    {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | (none)")
        print()
        time.sleep(0.5)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Fetching subject URLs...")
    subjects = get_subject_urls()
    print(f"Found {len(subjects)} subjects\n")

    all_courses = []

    for i, (dept_name, dept_code, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] {dept_code} - {dept_name}")
        try:
            courses = scrape_subject(dept_name, dept_code, url)
            all_courses.extend(courses)
            print(f"  → {len(courses)} courses")
            time.sleep(0.5)
        except Exception as e:
            print(f"  ERROR: {e}")
            time.sleep(1)

    fieldnames = [
        "School Name", "Type", "Program Name", "Credential",
        "Course Code", "Course Name", "Description", "Prerequisites",
    ]
    with open("usc_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to usc_courses.csv")


if __name__ == "__main__":
    # test()
    # debug_html()
    main()