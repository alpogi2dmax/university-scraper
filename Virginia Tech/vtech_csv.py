import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://catalog.vt.edu"
COURSE_DESC_URL = f"{BASE}/undergraduate/course-descriptions/"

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
    # VT format: "CS 2114", "MATH 2114", "CEE 2804"
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{4})\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    """Scrape the sidebar from any course description page to get all subjects."""
    resp = SESSION.get(COURSE_DESC_URL + "cee/", timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.select("a[href*='/undergraduate/course-descriptions/']"):
        href = a.get("href", "")
        # Only subject pages — must end with a subject slug and slash
        if re.search(r"/undergraduate/course-descriptions/[a-z0-9]+/$", href):
            full_url = BASE + href if href.startswith("/") else href
            name_text = clean(a.get_text())
            # Strip subject code in parens: "Civil and Environmental Engineering (CEE)"
            name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))

    return subjects

def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    course_header = re.compile(
        r"^([A-Z]{2,5}\s+\d{4}[A-Z]?)\s*[-–]\s*(.+?)\s*\([\d\-]+\s*credits?\)",
        re.IGNORECASE
    )

    # DEBUG: find all matching divs and print their parent
    matches = []
    for div in soup.find_all("div", class_=False):
        text = clean(div.get_text(" "))
        if course_header.match(text):
            parent = div.parent
            print(f"  DIV parent: <{parent.name}> class={parent.get('class')} id={parent.get('id')}")
            matches.append(div)
    print(f"  Total matching divs: {len(matches)}")

    return []

# def scrape_subject(subject_name, url):
#     resp = SESSION.get(url, timeout=30)
#     soup = BeautifulSoup(resp.text, "html.parser")

#     courses = []

#     # VT course pages use <h2> or <p> with course header pattern
#     # e.g. "CEE 2804 - Introduction to Civil and Environmental Engineering (3 credits)"
#     # followed by description paragraphs

#     # Find the main content area
#     content = (
#         soup.find("div", id="contentarea") or
#         soup.find("div", class_="contentarea") or
#         soup.find("main") or
#         soup.find("body")
#     )

#     course_header = re.compile(
#         r"^([A-Z]{2,5}\s+\d{4}[A-Z]?)\s*[-–]\s*(.+?)\s*\([\d\-]+\s*credits?\)",
#         re.IGNORECASE
#     )

#     # Collect all text blocks
#     all_tags = content.find_all(["h2", "h3", "p", "div"])

#     i = 0
#     while i < len(all_tags):
#         tag = all_tags[i]
#         text = clean(tag.get_text(" "))

#         m = course_header.match(text)
#         if m:
#             code = clean(m.group(1))
#             name = clean(m.group(2))

#             # Gather description from subsequent sibling tags
#             desc_parts = []
#             j = i + 1
#             while j < len(all_tags):
#                 next_text = clean(all_tags[j].get_text(" "))
#                 if course_header.match(next_text):
#                     break
#                 if next_text and next_text not in text:
#                     desc_parts.append(next_text)
#                 j += 1

#             body = " ".join(desc_parts)

#             # Extract prereqs
#             prereqs = ""
#             prereq_split = re.split(r"[Pp]re(?:requisite)?[s]?\s*:", body, maxsplit=1)
#             if len(prereq_split) > 1:
#                 prereq_text = re.split(r"\b(Co-req|Coreq|Note|Credit)", prereq_split[1])[0]
#                 prereqs = extract_prereq_codes(prereq_text, current_code=code)
#                 description = clean(prereq_split[0])
#             else:
#                 description = body

#             for stop in ["Co-req", "Coreq", "Pathway Concept", "Instructional Contact"]:
#                 if stop in description:
#                     description = description.split(stop)[0]
#             description = clean(description)

#             courses.append({
#                 "School Name": "Virginia Tech",
#                 "Type": "Public University",
#                 "Program Name": subject_name,
#                 "Credential": "",
#                 "Course Code": code,
#                 "Course Name": name,
#                 "Description": description,
#                 "Prerequisites": prereqs,
#             })

#             i = j
#         else:
#             i += 1

#     return courses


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

    with open("vtech_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to vtech_courses.csv")


if __name__ == "__main__":
    test()