import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://hooslist.virginia.edu"
INDEX_URL = f"{BASE}/CourseCatalog/Index"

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
    # UVA format: "MATH 1310", "CS 2100"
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

    for a in soup.select("a[href*='/CourseCatalog/Group/']"):
        href = a.get("href", "")
        full_url = BASE + href if href.startswith("/") else href
        name = clean(a.get_text())
        if name and full_url not in seen:
            seen.add(full_url)
            subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []
    seen = set()

    body = soup.get_text("\n")
    lines = [clean(l) for l in body.split("\n")]

    course_code_re = re.compile(r"^([A-Z]{2,6}\s+\d{4}[A-Z]?)$")

    i = 0
    while i < len(lines):
        line = lines[i]
        m = course_code_re.match(line)
        if m and line not in seen:
            code = line
            seen.add(code)

            # Next non-empty line is the name
            name = ""
            j = i + 1
            while j < len(lines) and not lines[j]:
                j += 1
            if j < len(lines):
                name = lines[j]
                # Strip "Offered Fall 2026" suffix
                name = re.sub(r"\s*\[?Offered .+$", "", name).strip()
                j += 1

            # Skip "Offered ..." lines
            while j < len(lines) and re.match(r"Offered ", lines[j]):
                j += 1

            # Next non-empty line is the description
            description = ""
            while j < len(lines):
                if not lines[j]:
                    j += 1
                    continue
                if lines[j].startswith("Course was offered"):
                    break
                if course_code_re.match(lines[j]):
                    break
                description = lines[j]
                j += 1
                break

            # Extract prereqs from description
            prereqs = ""
            prereq_split = re.split(r"[Pp]rerequisite[s]?\s*:", description, maxsplit=1)
            if len(prereq_split) > 1:
                prereq_sentence = prereq_split[1].split(".")[0]
                prereqs = extract_prereq_codes(prereq_sentence, current_code=code)
                description = clean(prereq_split[0])

            if code and name:
                courses.append({
                    "School Name": "University of Virginia",
                    "Type": "Public University",
                    "Program Name": subject_name,
                    "Credential": "",
                    "Course Code": code,
                    "Course Name": name,
                    "Description": description,
                    "Prerequisites": prereqs,
                })
            i = j
        else:
            i += 1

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

    with open("uva_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uva_courses.csv")


if __name__ == "__main__":
    main()