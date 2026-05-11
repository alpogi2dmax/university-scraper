"""
University of Tennessee, Knoxville — Course Scraper
Catalog: https://catalog.utk.edu (Acalog)
Fixes:
  - Asterisk course codes: "ADPR 265*"
  - "(RE) Prerequisite(s):" label with parens and prefix
  - "(RE) Corequisite(s):" label
  - Course code+name bleeding into same field for starred courses

Run:
    pip install requests beautifulsoup4
    python scrape_utk.py
Output:
    utk_courses.csv
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://catalog.utk.edu"
CATOID = "54"
NAVOID = "11523"
LIST_URL = (
    f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"
    f"&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]="
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def clean(text):
    if not text:
        return ""
    # Replace non-breaking spaces and normalize whitespace
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    """Extract course codes like 'ACCT 311', 'INMT 341' from prereq text."""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_course_links(max_pages=999):
    links = []
    page = 1

    # UTK dept pattern in list page: "(AC) Applied Computing"
    utk_dept_pattern = re.compile(r"^\(([A-Z]+)\)\s+(.+)$")

    while True:
        url = LIST_URL + str(page)
        resp = SESSION.get(url, timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        current_dept = ""

        for td in soup.find_all("td"):
            all_anchors = td.find_all("a", href=re.compile(r"preview_course_nopop"))
            text = clean(td.get_text())

            if not all_anchors:
                dm = utk_dept_pattern.match(text)
                if dm:
                    current_dept = clean(dm.group(2))
                continue

            if len(all_anchors) == 1:
                a = all_anchors[0]
                coid_match = re.search(r"coid=(\d+)", a["href"])
                if not coid_match:
                    continue
                coid = coid_match.group(1)
                title = clean(a.get_text())

                # UTK formats:
                #   "ACCT 311 - Intermediate Financial Accounting I"
                #   "ADPR 265* - Communicating in a Diverse and Global Society"
                #   "ADPR 340R* - Advertising Research Methods"
                m = re.match(r"^([A-Z]{2,6}\s+\d{3,4}[A-Z]?\*?)\s+-\s+(.*)", title)
                if m:
                    code = clean(m.group(1))
                    name = clean(m.group(2))
                else:
                    code = title
                    name = ""

                links.append((current_dept, code, name, coid))

        next_btn = soup.find("a", string=re.compile(r"Next|Forward"))
        if not next_btn or page >= max_pages:
            break
        page += 1
        print(f"  Page {page}, found {len(links)} so far...")
        time.sleep(0.5)

    return links


def get_course_detail(coid):
    url = f"{BASE}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
    SESSION.headers.update({
        "Referer": f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"
    })
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    content = soup.find("td", class_="block_content")
    if not content:
        return "", ""

    h1 = None
    for tag in content.find_all("h1"):
        if re.search(r"[A-Z]{2,6}\s+\d{3,4}", tag.get_text()):
            h1 = tag
            break

    if not h1:
        return "", ""

    # Gather all text after the h1
    text = ""
    for sibling in h1.next_siblings:
        if hasattr(sibling, "get_text"):
            text += sibling.get_text(" ") + " "
        else:
            text += str(sibling)
    text = clean(text)

    # Strip junk suffixes
    for stop in ["Back to Top", "Print-Friendly Page", "Facebook this Page"]:
        if stop in text:
            text = text.split(stop)[0]

    text = re.sub(r"^\.\s*", "", text)
    text = re.sub(r"^\d+\s+Credit Hours?\s*", "", text).strip()

    # UTK uses "(RE) Prerequisite(s):" and "(RE) Corequisite(s):"
    # Pattern covers:
    #   "Prerequisite(s):"
    #   "(RE) Prerequisite(s):"
    #   "Prerequisite/Corequisite:"
    #   "(RE) Corequisite(s):"
    prereq_pattern = re.compile(
        r"(?:\(RE\)\s*)?(?:[Pp]rerequisite[s]?|[Cc]orequisite[s]?)"
        r"(?:\([sS]\))?(?:\s*/\s*(?:[Pp]rerequisite[s]?|[Cc]orequisite[s]?)(?:\([sS]\))?)?\s*:"
    )

    prereq_match = prereq_pattern.split(text, maxsplit=1)
    prereqs = ""
    description = ""

    if len(prereq_match) > 1:
        before = clean(prereq_match[0])
        after = prereq_match[1]
        # Prereq text ends at next sentence that starts a new topic
        prereq_sentence = re.split(r"\.\s+[A-Z]", after)[0]
        prereq_sentence = re.split(
            r"\b(Cross-listed|Note|Offered|Credit|Comment|Registration|Repeatability|Grading)",
            prereq_sentence
        )[0]
        prereqs = extract_prereq_codes(prereq_sentence)
        remainder = after[len(prereq_sentence):].lstrip(". ").strip()
        description = clean(before) if before else clean(remainder)
    else:
        description = text

    # Strip trailing noise from description
    for stop in ["Cross-listed", "Offered only", "Credit not allowed", "Note:",
                 "Comment(s):", "Registration Restriction", "Repeatability:"]:
        if stop in description:
            description = description.split(stop)[0]
    description = clean(description)

    return description, prereqs


def test():
    """Test a few courses from 2 departments."""
    print("Collecting links (pages 1-2 only)...")
    links = get_course_links(max_pages=2)
    print(f"Found {len(links)} courses on pages 1-2\n")

    for dept, code, name, coid in links[:5]:
        print(f"Course : {code} - {name}  (dept={dept}, coid={coid})")
        desc, prereqs = get_course_detail(coid)
        print(f"  Desc  : {desc[:120]}...")
        print(f"  Prereq: {prereqs}")
        print()
        time.sleep(0.4)


def main():
    print("Collecting course links...")
    links = get_course_links()
    print(f"Found {len(links)} courses across all pages")

    all_courses = []

    for i, (dept, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  Fetching details {i}/{len(links)}...")
        try:
            description, prereqs = get_course_detail(coid)
            all_courses.append({
                "School Name": "University of Tennessee, Knoxville",
                "Type": "Public University",
                "Program Name": dept,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs,
            })
            time.sleep(0.4)
        except Exception as e:
            print(f"  Error on {code}: {e}")
            time.sleep(1)

    fieldnames = [
        "School Name", "Type", "Program Name", "Credential",
        "Course Code", "Course Name", "Description", "Prerequisites",
    ]
    with open("utk_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to utk_courses.csv")


if __name__ == "__main__":
    test()
    # main()