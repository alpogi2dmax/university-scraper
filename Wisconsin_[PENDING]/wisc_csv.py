import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://guide.wisc.edu"
INDEX_URL = f"{BASE}/courses/"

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
    # UW-Madison format: "MATH 221", "COMP SCI 300", "C&E SOC 360"
    codes = re.findall(r"\b([A-Z][A-Z&\s]{1,10}?\s+\d{3})\b", text)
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
    for a in soup.select("a[href^='/courses/']"):
        href = a["href"]
        # Only subject pages: /courses/math/ not /courses/ itself
        if href.count("/") == 3 and href != "/courses/":
            name = clean(a.get_text())
            # Strip the subject code in parens: "Mathematics (MATH)" -> "Mathematics"
            name = re.sub(r"\s*\([^)]+\)$", "", name).strip()
            full_url = BASE + href
            subjects.append((name, full_url))

    # Dedupe
    seen = set()
    result = []
    for name, url in subjects:
        if url not in seen:
            seen.add(url)
            result.append((name, url))
    return result


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []

    for block in soup.select("div.courseblock"):
        # Course title block: "MATH 96 — PREPARATORY ALGEBRA"
        title_el = block.select_one("p.courseblocktitle, h2.courseblocktitle, .cb_title")
        if not title_el:
            continue

        title_text = clean(title_el.get_text(" "))
        # Parse "MATH 96 — PREPARATORY ALGEBRA" or "MATH 96 - PREPARATORY ALGEBRA"
        m = re.match(r"^([A-Z][A-Z&/\s]+?\d{3}\w?)\s*[—\-–]+\s*(.+?)(?:\s+\d+\s*credits?)?$",
                     title_text, re.IGNORECASE)
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2))
        else:
            code = title_text
            name = ""

        # Description
        desc_el = block.select_one("p.courseblockdesc, div.courseblockdesc, .cb_desc")
        description = clean(desc_el.get_text(" ")) if desc_el else ""

        # Requisites — look for "Requisites:" label
        prereqs = ""
        for p in block.find_all(["p", "div"]):
            text = clean(p.get_text(" "))
            if text.startswith("Requisites:"):
                prereq_text = text[len("Requisites:"):].strip()
                prereqs = extract_prereq_codes(prereq_text, current_code=code)
                break

        courses.append({
            "School Name": "University of Wisconsin-Madison",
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

    for name, url in subjects[:2]:
        print(f"\nScraping: {name} ({url})")
        courses = scrape_subject(name, url)
        print(f"  {len(courses)} courses found")
        for c in courses[:3]:
            print(f"  {c['Course Code']} | {c['Course Name'][:50]} | prereqs: {c['Prerequisites']}")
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
            time.sleep(0.5)
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(1)

    with open("uwmadison_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uwmadison_courses.csv")


if __name__ == "__main__":
    main()