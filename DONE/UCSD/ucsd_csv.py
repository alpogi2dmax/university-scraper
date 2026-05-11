import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE_URL = "https://catalog.ucsd.edu"
INDEX_URL = f"{BASE_URL}/front/courses.html"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


# ----------------------------
# UTIL: CLEAN TEXT
# ----------------------------
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------
# EXTRACT PREREQ COURSE CODES
# ----------------------------
def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"[A-Z][A-Z0-9/\s]{1,10}?\s+\d{1,3}[A-Z]{0,2}", text)
    cleaned = [clean(c) for c in codes if clean(c) != current_code]
    return ", ".join(cleaned)


# ----------------------------
# GET DEPARTMENT COURSE LINKS
# ----------------------------
def get_course_links():
    res = requests.get(INDEX_URL, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    print(f"Status: {res.status_code}, total links: {len(soup.select('a[href]'))}")

    links = []
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        # Only course pages: /courses/DEPT.html
        if "courses/" in href and href.endswith(".html") and "index" not in href:
            # Resolve to absolute URL
            if href.startswith("http"):
                full_url = href
            elif href.startswith("/"):
                full_url = BASE_URL + href
            else:
                full_url = BASE_URL + "/courses/" + href.split("courses/")[-1]

            # Get department name from the parent <p> tag text
            parent = a.find_parent("p")
            if parent:
                # Take text before the [ bracket
                full_line = clean(parent.get_text(" ", strip=True))
                subject_name = clean(full_line.split("[")[0])
            else:
                subject_name = clean(a.text)

            if subject_name:
                links.append((subject_name, full_url))

    # Dedupe by URL preserving order
    seen = set()
    result = []
    for name, url in links:
        if url not in seen:
            seen.add(url)
            result.append((name, url))

    return result


# ----------------------------
# SCRAPE ONE DEPARTMENT PAGE
# ----------------------------
def scrape_department(subject_name, url):
    res = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    h1 = soup.find("h1")
    if h1:
        subject_name = clean(h1.get_text(" ", strip=True))

    courses = []

    for strong in soup.find_all("strong"):
        strong.replace_with(strong.get_text())

    main = soup.find("div", class_="col-md-12") or soup.find("main") or soup
    paragraphs = [clean(p.get_text(" ", strip=True)) for p in main.find_all("p")]

    course_header = re.compile(
        r"^([A-Z]{2,8}\s+\d{1,3}[A-Z]{0,2})\.\s+(.+?)\s+\([\d\-,\s]+\)$"
    )

    i = 0
    while i < len(paragraphs):
        match = course_header.match(paragraphs[i])
        if match:
            code = clean(match.group(1))
            name = clean(match.group(2))

            # Next paragraph is the description
            body = paragraphs[i + 1] if i + 1 < len(paragraphs) else ""

            # If description doesn't have prereqs, check the paragraph after
            if "Prerequisite" not in body and i + 2 < len(paragraphs):
                next_p = paragraphs[i + 2]
                if not course_header.match(next_p) and "Prerequisite" in next_p:
                    body = body + " " + next_p

            # Check it's not another course header
            if course_header.match(body):
                body = ""

            prereqs = ""
            if "Prerequisites:" in body or "Prerequisite:" in body:
                parts = re.split(r"Prerequisites?:", body, maxsplit=1)
                description = clean(parts[0])
                prereqs = extract_prereq_codes(parts[1], current_code=code)
            else:
                description = body

            for stop in ["(Formerly", "May be taken", "Students may not", "Note:"]:
                if stop in description:
                    description = description.split(stop)[0]
            description = clean(description)

            courses.append({
                "School Name": "University of California, San Diego",
                "Type": "Public University",
                "Program Name": subject_name,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs
            })

        i += 1

    return courses, subject_name


# ----------------------------
# MAIN
# ----------------------------
def main():
    course_links = get_course_links()
    print(f"Found {len(course_links)} departments")

    all_courses = []

    # for subject_name, url in course_links[:2]:
    #     print(f"Scraping {subject_name}...")
    #     courses = scrape_department(subject_name, url)
    #     for c in courses[:3]:
    #         print(c)
    #     print()

    for subject_name, url in course_links:
        print(f"Scraping {subject_name}...")

        try:
            courses, subject_name = scrape_department(subject_name, url)  # unpack tuple
            all_courses.extend(courses)
            print(f"  → {len(courses)} courses found")
            time.sleep(0.8)

        except Exception as e:
            print(f"  Error: {url} -> {e}")

    # Save CSV
    with open("ucsd_courses.csv", "w", newline="", encoding="utf-8") as f:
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

    print(f"\nSaved {len(all_courses)} courses to ucsd_courses.csv")


if __name__ == "__main__":
    main()