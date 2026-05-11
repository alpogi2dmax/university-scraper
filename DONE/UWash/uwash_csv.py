import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://www.washington.edu"
INDEX_URL = f"{BASE}/students/crscat/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    # UW format: "MATH 124", "CSE 142", "B MATH 144", "Q SCI 291"
    codes = re.findall(r"\b([A-Z][A-Z &]{0,8}?\s+\d{3}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        # Match bare filename links like "afamst.html"
        if re.match(r"^[a-z][a-z0-9]+\.html$", href) and "glossary" not in href:
            full_url = f"https://www.washington.edu/students/crscat/{href}"
            name_text = clean(a.get_text())
            name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []

    # UW course pages use <p> with <b> for course header
    # Pattern: <b>MATH 124 Calculus with Analytic Geometry I (5) NSc, RSN</b>
    # Followed by description text in same or next <p>

    body = soup.find("body")
    if not body:
        return courses

    paragraphs = body.find_all("p")

    course_header = re.compile(
        r"^([A-Z][A-Z &/]{0,10}?\s+\d{3}[A-Z]?)\s+(.+?)\s+\([\d\s\-,/]+\)",
    )

    for p in paragraphs:
        b = p.find("b")
        if not b:
            continue

        header_text = clean(b.get_text())
        m = course_header.match(header_text)
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2))

        # Full paragraph text for description
        full_text = clean(p.get_text(" "))

        # Strip the header part from the front
        header_end = header_text
        if header_end in full_text:
            body_text = full_text[full_text.index(header_end) + len(header_end):].strip()
        else:
            body_text = full_text

        # Strip "View course details in MyPlan: ..." from end
        body_text = re.sub(r"View course details in MyPlan:.*$", "", body_text).strip()

        # Extract prereqs
        prereqs = ""
        prereq_split = re.split(r"[Pp]rerequisite[s]?\s*:", body_text, maxsplit=1)
        if len(prereq_split) > 1:
            prereq_text = prereq_split[1]
            # Cut at "Offered:" or "Credit" or "Note:"
            prereq_text = re.split(r"\b(Offered|Credit|Note|Recommended|Instructor)", prereq_text)[0]
            prereqs = extract_prereq_codes(prereq_text, current_code=code)
            description = clean(prereq_split[0])
        else:
            description = body_text

        # Clean up description
        for stop in ["Offered:", "Credit/no-credit", "Credit does not apply",
                     "View course details", "Recommended:"]:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "School Name": "University of Washington",
            "Type": "Public University",
            "Program Name": subject_name,
            "Credential": "",
            "Course Code": code,
            "Course Name": name,
            "Description": description,
            "Prerequisites": prereqs,
        })

    return courses


def test():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    # Test 2 subjects: one with prereqs (CSE), one without (Art)
    targets = [s for s in subjects if any(x in s[0].lower() for x in ["computer", "math"])]
    for name, url in targets[:2]:
        print(f"\nScraping: {name} ({url})")
        courses = scrape_subject(name, url)
        print(f"  {len(courses)} courses found")
        # Show first 3 with prereqs, then first 3 without
        with_prereqs    = [c for c in courses if c["Prerequisites"]][:3]
        without_prereqs = [c for c in courses if not c["Prerequisites"]][:2]
        print("  -- With prereqs --")
        for c in with_prereqs:
            print(f"    {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | {c['Prerequisites']}")
        print("  -- Without prereqs --")
        for c in without_prereqs:
            print(f"    {c['Course Code']:12s} | {c['Course Name'][:35]:35s} | (none)")
        time.sleep(0.5)


def main():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    all_courses = []

    for i, (name, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] Scraping {name}...")
        try:
            courses = scrape_subject(name, url)
            all_courses.extend(courses)
            print(f"  → {len(courses)} courses")
            time.sleep(0.4)
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(1)

    with open("uwashington_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uwashington_courses.csv")


if __name__ == "__main__":
    # test()
    main()