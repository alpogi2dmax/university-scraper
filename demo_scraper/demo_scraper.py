"""
Show & Tell Demo — Web Scraping with Beautiful Soup
University of Oregon Course Catalog
https://catalog.uoregon.edu/courses/crs-cs/
"""

import requests
from bs4 import BeautifulSoup
import re


# ── Step 1: Fetch the page ────────────────────────────────────────────────────

URL = "https://catalog.uoregon.edu/courses/crs-actg/"

response = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"})
print(f"Status: {response.status_code}")
print(f"Page size: {len(response.text):,} characters\n")


# ── Step 2: Parse the HTML ────────────────────────────────────────────────────

soup = BeautifulSoup(response.text, "html.parser")
# print(soup)


# ── Step 3: Find all course blocks ───────────────────────────────────────────

course_blocks = soup.find_all("div", class_="courseblock")
print(f"Found {len(course_blocks)} course blocks\n")
print("=" * 70)
# print(course_blocks[0])


# ── Step 4: Extract data from each block ─────────────────────────────────────

courses = []

for block in course_blocks[:8]:  # show first 8 for demo

    # Course title: "ACTG 350. Intermediate Accounting I. 4 Credits."
    title_tag = block.find("p", class_="courseblocktitle")
    if not title_tag:
        continue

    raw_title = title_tag.get_text(strip=True)

    # Parse code and name from title using regex
    match = re.match(
        r"^([A-Z]+\s+\d+[A-Z0-9]*)\.\s+(.+?)\.\s+[\d\-\.]+\+?\s*Credits?\.",
        raw_title,
        re.IGNORECASE
    )
    if not match:
        continue

    code = match.group(1)
    name = match.group(2)

    # Description paragraph
    desc_tag = block.find("p", class_="courseblockdesc")
    desc_text = desc_tag.get_text(strip=True) if desc_tag else ""

    # Prerequisites — UO uses "Requisites: Prereq: ACTG 350."
    prerequisites = ""
    prereq_match = re.search(
        r"Requisites?:.*?Prereq(?:uisites?)?:\s*(.+?)(?:\.|$)",
        desc_text,
        re.IGNORECASE
    )
    if prereq_match:
        prereq_raw = prereq_match.group(1)
        # Extract course codes like "ACTG 350", "FIN 316"
        codes = re.findall(r"\b([A-Z]{1,6}\s+\d+[A-Z0-9]*)\b", prereq_raw)
        prerequisites = ", ".join(codes)

    # Clean description — remove the Requisites line
    description = re.split(r"Requisites?:", desc_text)[0].strip()

    courses.append({
        "code":          code,
        "name":          name,
        "description":   description,
        "prerequisites": prerequisites,
    })

    # ── Print result ──────────────────────────────────────────────────────────
    print(f"Code:    {code}")
    print(f"Name:    {name}")
    print(f"Desc:    {description[:100]}...")
    print(f"Prereqs: {prerequisites or '(none)'}")
    print("-" * 70)


print(f"\nExtracted {len(courses)} courses total")