import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://catalogue.uvm.edu"
INDEX_URL = f"{BASE}/undergraduate/courses/courselist/"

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
    # UVM format: "MATH 1212", "STAT 1410", "CS 2201"
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{4})\b", text)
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

    for a in soup.select("a[href*='/undergraduate/courses/courselist/']"):
        href = a.get("href", "")
        # Only subject pages: /undergraduate/courses/courselist/SUBJ/
        if re.search(r"/courselist/[a-z0-9_]+/$", href):
            full_url = BASE + href if href.startswith("/") else href
            name_text = clean(a.get_text())
            # Strip subject code in parens: "Classics (CLAS)" -> "Classics"
            name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []

    # UVM uses div.courseblock with p.courseblocktitle and p.courseblockdesc
    for block in soup.select("div.courseblock"):
        title_el = block.select_one("p.courseblocktitle, .cb_title")
        if not title_el:
            continue

        title_text = clean(title_el.get_text(" "))
        # Pattern: "CLAS 1010. Greek and Roman Mythology. 3 Credits."
        m = re.match(
            r"^([A-Z]{2,6}\s+\d{4}[A-Z]?)\.\s+(.+?)\.\s+[\d\-]+\s+Credits?\.",
            title_text
        )
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2))

        # Description — look for courseblockdesc or just all p tags in block
        desc_el = block.select_one("p.courseblockdesc, .cb_desc")
        if desc_el:
            full_desc = clean(desc_el.get_text(" "))
        else:
            # Fallback: grab all p text after title
            parts = []
            for p in block.find_all("p"):
                t = clean(p.get_text(" "))
                if t and t != title_text:
                    parts.append(t)
            full_desc = " ".join(parts)
        
        description = full_desc
        # Extract prerequisites
        prereqs = ""
        for label in ["Prerequisites:", "Prerequisite:", "Pre/co-requisites:",
               "Pre/Co-requisites:", "Pre/Co-Requisites:", "Pre/Co-requisite:",
               "Pre/co-requisite:", "Prerequisite/Corequisite:"]:
            if label in full_desc:
                parts = full_desc.split(label, 1)
                description = clean(parts[0])
                prereq_text = parts[1].split(".")[0]
                prereqs = extract_prereq_codes(prereq_text, current_code=code)
                break

        # Clean trailing noise
        for stop in ["View Course Directory", "Catamount Core:", "May be repeated"]:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "School Name": "University of Vermont",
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
            time.sleep(0.4)
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(1)

    with open("uvermont_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uvermont_courses.csv")


if __name__ == "__main__":
    main()