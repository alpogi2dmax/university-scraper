import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE_URL = "https://catalogue.uci.edu"
ALL_COURSES_URL = f"{BASE_URL}/allcourses/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

STOP_TOKENS = [
    "Repeatability:",
    "Overlaps with",
    "Same as",
    "Restriction",
    "Corequisite",
]


# ----------------------------
# UTIL: CLEAN TEXT
# ----------------------------
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------
# GET SUBJECT LINKS
# ----------------------------
def get_subject_links():
    res = requests.get(ALL_COURSES_URL, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    links = []
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        # Subject pages are like /allcourses/cse/ — two levels deep
        if href.startswith("/allcourses/") and href.count("/") == 3:
            full_url = BASE_URL + href
            subject_name = clean(a.text)
            if subject_name:
                links.append((subject_name, full_url))

    return list(dict.fromkeys(links))  # dedupe preserving order


# ----------------------------
# SCRAPE ONE SUBJECT PAGE
# ----------------------------
def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"[A-Z][A-Z0-9&/\s]{1,10}?\s+\d{1,3}[A-Z]?", text)
    cleaned = [clean(c) for c in codes if clean(c) != current_code]
    return ", ".join(cleaned)

def scrape_subject(subject_name, url):
    res = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    courses = []

    # UCI courses are in #courseinventorycontainer, inside div.courseblock
    blocks = soup.select("div.courseblock")

    for block in blocks:
        # Code: span.detail-code
        code_el = block.select_one("span.detail-code")
        # Title: span.detail-title
        title_el = block.select_one("span.detail-title")
        # Description: div.courseblockextra
        desc_el = block.select_one("div.courseblockextra")
        # Prerequisites: span.detail-prereqs
        prereq_el = block.select_one("span.detail-prereqs")

        if not code_el:
            continue

        code = re.sub(r"\.$", "", clean(code_el.get_text(" ", strip=True)))
        name = re.sub(r"\.$", "", clean(title_el.get_text(" ", strip=True))) if title_el else ""
        description = clean(desc_el.get_text(" ", strip=True)) if desc_el else ""
        prerequisites = extract_prereq_codes(prereq_el.get_text(" ", strip=True)) if prereq_el else ""

        courses.append({
            "School Name": "University of California, Irvine",
            "Type": "Public University",
            "Program Name": subject_name,
            "Credential": "",
            "Course Code": code,
            "Course Name": name,
            "Description": description,
            "Prerequisites": prerequisites
        })

    return courses


# ----------------------------
# MAIN
# ----------------------------
def main():
    subject_links = get_subject_links()
    print(f"Found {len(subject_links)} subjects")

    # for subject_name, url in subject_links[:2]:
    #     courses = scrape_subject(subject_name, url)
    #     for c in courses[:3]:
    #         print(c)

    all_courses = []

    for subject_name, url in subject_links:
        print(f"Scraping {subject_name}...")

        try:
            courses = scrape_subject(subject_name, url)
            all_courses.extend(courses)
            print(f"  → {len(courses)} courses found")
            time.sleep(0.8)

        except Exception as e:
            print(f"  Error: {url} -> {e}")

    # Save CSV
    with open("uci_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name",
            "Type",
            "Program Name",
            "Credential",
            "Course Code",
            "Course Name",
            "Description",
            "Prerequisites"
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nSaved {len(all_courses)} courses to uci_courses.csv")


if __name__ == "__main__":
    main()