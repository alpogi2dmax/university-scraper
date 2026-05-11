"""
UT Austin Course Scraper
Catalog: https://catalog.utexas.edu/general-information/coursesatoz/
Pattern: Courseleaf/Modern Campus HTML — one page per subject,
         div.courseblock > h2.courseblocktitle + p.courseblockdesc
         (same engine as UW-Madison's CourseLoop but different class names)

Run:
    pip install requests beautifulsoup4
    python scrape_utaustin.py
Output:
    utaustin_courses.csv
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://catalog.utexas.edu"
INDEX_URL = f"{BASE}/general-information/coursesatoz/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes_from_tag(p_tag, current_code=""):
    """
    Extract prereq course codes from bubblelink anchors in the prereq portion of a <p> tag.
    UT Austin encodes codes in href: href="/search/?P=ACC%20311" → "ACC 311"
    Falls back to regex on plain text for any missed cases.
    """
    from urllib.parse import unquote

    seen = set()
    result = []

    def add(code):
        code = clean(code)
        if code and code != current_code and code not in seen:
            seen.add(code)
            result.append(code)

    for a in p_tag.find_all("a", class_="bubblelink"):
        href = a.get("href", "")
        m = re.search(r"[?&]P=([^&]+)", href)
        if m:
            add(unquote(m.group(1)).replace("%20", " "))

    # Fallback: plain-text codes not wrapped in anchors (e.g. "Twenty-four semester hours")
    # Only run if we got nothing from anchors
    if not result:
        text = p_tag.get_text(" ")
        codes = re.findall(r"\b([A-Z][A-Z0-9]*(?: [A-Z][A-Z0-9]*)?\s+\d{3,4}[A-Z]?)\b", text)
        for c in codes:
            add(c)

    return ", ".join(result)


def get_subject_urls():
    """
    Scrape the A-Z index page for all subject page URLs.
    Returns list of (subject_name, url) tuples.
    e.g. ("Accounting", "https://catalog.utexas.edu/general-information/coursesatoz/acc/")
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    # Subject links are in the sidebar nav under the Courses section
    # They look like: <a href="/general-information/coursesatoz/acc/">ACC - Accounting</a>
    for a in soup.find_all("a", href=re.compile(r"/general-information/coursesatoz/[^/]+/$")):
        href = a["href"]
        # Skip the parent index page itself
        if href.rstrip("/").endswith("coursesatoz"):
            continue
        full_url = BASE + href if href.startswith("/") else href
        label = clean(a.get_text())
        # Parse "ACC - Accounting" → dept_code="ACC", dept_name="Accounting"
        m = re.match(r"^([A-Z][A-Z0-9 ]+?)\s+-\s+(.+)$", label)
        if m:
            dept_code = clean(m.group(1))
            dept_name = clean(m.group(2))
        else:
            dept_code = ""
            dept_name = label
        subjects.append((dept_code, dept_name, full_url))

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for item in subjects:
        if item[2] not in seen:
            seen.add(item[2])
            unique.append(item)
    return unique


def parse_subject_page(dept_code, dept_name, url):
    """
    Fetch a subject page and extract all courses.
    UT Austin uses Courseleaf: div.courseblock with:
      h2.courseblocktitle  → "ACC 311. Accounting for Unlocking Business Value. 3 Hours."
      p.courseblockdesc    → description text
      p (with "Prerequisite" label) → prereqs
    Returns list of course dicts.
    """
    try:
        resp = SESSION.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    courses = []


    # UT Austin uses h5 for course titles with p siblings — no wrapping courseblock div.
    # Format: <h5>ACC 311 (TCCN: ACCT 2301). Fundamentals of Financial Accounting.</h5>
    #         <p>Description text. Prerequisite: ACC 310.</p>
    content = soup.find("div", class_="page_content") or soup.find("body")
    if not content:
        print(f"  No page_content found at {url}")
        return []

    h5_tags = content.find_all("h5")
    if not h5_tags:
        print(f"  No courseblocks found at {url}")
        return []

    for h5 in h5_tags:
        title_text = clean(h5.get_text(" ", strip=True))

        # Strip optional TCCN annotation: "(TCCN: ACCT 2301)"
        title_text = re.sub(r"\s*\(TCCN:[^)]+\)", "", title_text).strip()

        # Split: "ACC 311. Fundamentals of Financial Accounting."
        m = re.match(r"^([A-Z][A-Z0-9 ]*?\s+\d{3,4}[A-Z]?H?)\.\s+(.+?)\.?\s*$", title_text)
        if m:
            course_code = clean(m.group(1))
            course_name = clean(m.group(2))
        else:
            parts = title_text.split(".", 1)
            course_code = clean(parts[0])
            course_name = clean(parts[1]).strip(".") if len(parts) > 1 else ""

        # Collect p siblings until the next h5
        desc_parts = []
        prereq_codes = ""
        for sib in h5.next_siblings:
            if getattr(sib, "name", None) == "h5":
                break
            if getattr(sib, "name", None) != "p":
                continue
            p_text = clean(sib.get_text(" ", strip=True))
            if not p_text:
                continue

            # Split on "Prerequisite:" to separate description from prereq portion
            prereq_split = re.split(
                r"[Pp]rerequisite[s]?(?:\s*/\s*[Cc]orequisite[s]?)?\s*:",
                p_text, maxsplit=1
            )
            if len(prereq_split) > 1:
                # Text before "Prerequisite:" → description
                before = clean(prereq_split[0])
                if before:
                    desc_parts.append(before)
                # Extract codes from the bubblelink anchors that fall AFTER
                # the "Prerequisite:" text node in the tag.
                # Rebuild a mini-soup of just the post-split portion.
                full_html = str(sib)
                split_idx = re.search(
                    r"[Pp]rerequisite[s]?(?:\s*/\s*[Cc]orequisite[s]?)?\s*:",
                    full_html
                )
                if split_idx:
                    prereq_html = full_html[split_idx.end():]
                    dummy = BeautifulSoup(f"<p>{prereq_html}</p>", "html.parser").find("p")
                    prereq_codes = extract_prereq_codes_from_tag(dummy, current_code=course_code)
            else:
                desc_parts.append(p_text)

        description = clean(" ".join(desc_parts))
        prereqs = prereq_codes

        courses.append({
            "School Name": "University of Texas at Austin",
            "Type": "Public University",
            "Program Name": dept_name,
            "Credential": "",
            "Course Code": course_code,
            "Course Name": course_name,
            "Description": description,
            "Prerequisites": prereqs,
        })

    return courses


def debug_html():
    """Show raw HTML for ACC 311 specifically to trace the ECO 304K issue."""
    from urllib.parse import unquote
    url = f"{BASE}/general-information/coursesatoz/acc/"
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    content = soup.find("div", class_="page_content") or soup.find("body")

    for h5 in content.find_all("h5"):
        h5_text = h5.get_text(" ", strip=True).replace("\u00a0", " ")
        if re.search(r"ACC\s+311\b", h5_text) and "311H" not in h5_text:
            print(f"\n=== h5: {h5_text[:60]} ===")
            for sib in h5.next_siblings:
                if getattr(sib, "name", None) == "h5":
                    break
                if getattr(sib, "name", None) == "p":
                    print(f"\nFull p HTML:\n{str(sib)}\n")
                    # Show all bubblelinks and their hrefs
                    for a in sib.find_all("a", class_="bubblelink"):
                        href = a.get("href","")
                        m = re.search(r"[?&]P=([^&]+)", href)
                        code = unquote(m.group(1)) if m else "?"
                        print(f"  anchor: text={a.get_text()!r:20} href_code={code!r}")
            break  # only ACC 311


def test():
    """Quick sanity check: scrape 2 subjects, print first 3 courses each."""
    test_subjects = [
        ("ACC", "Accounting",   f"{BASE}/general-information/coursesatoz/acc/"),
        ("C S", "Computer Science", f"{BASE}/general-information/coursesatoz/c-s/"),
    ]
    for dept_code, dept_name, url in test_subjects:
        print(f"\n=== {dept_code} - {dept_name} ===")
        courses = parse_subject_page(dept_code, dept_name, url)
        print(f"  Total courses found: {len(courses)}")
        for c in courses[:3]:
            print(f"  Code : {c['Course Code']}")
            print(f"  Name : {c['Course Name']}")
            print(f"  Desc : {c['Description'][:100]}...")
            print(f"  Prereq: {c['Prerequisites']}")
            print()


def main():
    print("Step 1: Collecting subject URLs from A-Z index...")
    subjects = get_subject_urls()
    print(f"  Found {len(subjects)} subjects")

    all_courses = []
    for i, (dept_code, dept_name, url) in enumerate(subjects):
        print(f"  [{i+1}/{len(subjects)}] {dept_code} - {dept_name}")
        courses = parse_subject_page(dept_code, dept_name, url)
        all_courses.extend(courses)
        if courses:
            print(f"    → {len(courses)} courses")
        time.sleep(0.5)

    print(f"\nStep 2: Writing CSV ({len(all_courses)} total courses)...")
    fieldnames = [
        "School Name", "Type", "Program Name", "Credential",
        "Course Code", "Course Name", "Description", "Prerequisites",
    ]
    with open("utaustin_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"Done! Saved to utaustin_courses.csv")


if __name__ == "__main__":
    # debug_html()
    # test()
    main()