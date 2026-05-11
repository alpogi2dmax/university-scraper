import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE_URL = "https://guide.berkeley.edu"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
}


# ----------------------------
# CLEAN TEXT
# ----------------------------
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------
# EXTRACT PREREQ COURSE CODES
# ----------------------------
def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"[A-Z]{2,}\s*\d+[A-Z]*", text)
    return ", ".join([c for c in codes if c != current_code])


# ----------------------------
# SEEDED DEPARTMENTS (WORKING)
# ----------------------------
def get_course_links():
    return [
        ("Computer Science", f"{BASE_URL}/courses/compsci/"),
        ("Mathematics", f"{BASE_URL}/courses/math/"),
        ("Data Science", f"{BASE_URL}/courses/datasci/"),
        ("Statistics", f"{BASE_URL}/courses/stat/"),
        ("Physics", f"{BASE_URL}/courses/physics/"),
    ]


# ----------------------------
# SCRAPE ONE DEPARTMENT
# ----------------------------
def scrape_department(subject_name, url):
    print(f"\nFetching {url}")
    res = requests.get(url, headers=HEADERS)

    soup = BeautifulSoup(res.text, "html.parser")

    courses = []

    # Berkeley course container
    blocks = soup.find_all("div", class_="courseblock")

    print(f"Found {len(blocks)} course blocks")

    for block in blocks:
        title = block.find("p", class_=re.compile("courseblocktitle"))
        desc = block.find("p", class_=re.compile("courseblockdesc"))

        if not title:
            continue

        title_text = clean(title.get_text(" ", strip=True))
        desc_text = clean(desc.get_text(" ", strip=True)) if desc else ""

        # Example:
        # COMPSCI 61A The Structure... 4 Units
        match = re.match(r"^([A-Z\s]+?\d+[A-Z]*)\s+(.*?)\s+\d+\s+Units", title_text)

        if not match:
            continue

        code = clean(match.group(1))
        name = clean(match.group(2))

        prereqs = ""
        description = desc_text

        if "Prerequisite" in desc_text:
            parts = re.split(r"Prerequisites?:", desc_text, maxsplit=1)
            description = clean(parts[0])
            prereqs = extract_prereq_codes(parts[1], current_code=code)

        courses.append({
            "School Name": "University of California, Berkeley",
            "Type": "Public University",
            "Program Name": subject_name,
            "Credential": "",
            "Course Code": code,
            "Course Name": name,
            "Description": description,
            "Prerequisites": prereqs
        })

    return courses


# ----------------------------
# TEST MODE (PRINT ONLY)
# ----------------------------
def test_sample():
    links = get_course_links()

    for subject_name, url in links[:2]:
        print(f"\n=== {subject_name} ===")

        courses = scrape_department(subject_name, url)

        if not courses:
            print("❌ No courses found")
            continue

        for c in courses[:3]:
            print(f"\n{c['Course Code']} - {c['Course Name']}")
            print(f"Desc: {c['Description'][:100]}...")
            print(f"Prereqs: {c['Prerequisites']}")


# ----------------------------
# FULL RUN (CSV)
# ----------------------------
def main():
    test_sample()
    # links = get_course_links()
    # all_courses = []

    # for subject_name, url in links:
    #     print(f"\nScraping {subject_name}...")
    #     courses = scrape_department(subject_name, url)
    #     all_courses.extend(courses)
    #     time.sleep(1)

    # with open("berkeley_courses.csv", "w", newline="", encoding="utf-8") as f:
    #     writer = csv.DictWriter(f, fieldnames=[
    #         "School Name",
    #         "Type",
    #         "Program Name",
    #         "Credential",
    #         "Course Code",
    #         "Course Name",
    #         "Description",
    #         "Prerequisites"
    #     ])
    #     writer.writeheader()
    #     writer.writerows(all_courses)

    # print(f"\nSaved {len(all_courses)} courses to berkeley_courses.csv")


if __name__ == "__main__":
    test_sample()   # <-- change to main() when ready