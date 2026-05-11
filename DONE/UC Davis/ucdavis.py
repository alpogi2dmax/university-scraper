import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE_URL = "https://catalog.ucdavis.edu"
SUBJECTS_URL = f"{BASE_URL}/courses-subject-code/"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

# Matches course headers like:
# EAE 001 — Title
# BIS 002A - Title
COURSE_RE = re.compile(
    r"([A-Z]{2,4}\s*\d{1,3}[A-Z]?)\s*[-—–]\s*(.+)"
)

STOP_TOKENS = [
    "Learning Activities:",
    "Grade Mode:",
]

# ----------------------------
# UTIL: CLEAN TEXT
# ----------------------------
def clean(text):
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------
# SPLIT DESCRIPTION / PREREQS
# ----------------------------
def split_fields(block):
    description = block
    prerequisites = ""

    if "Prerequisite" in description:
        parts = description.split("Prerequisite", 1)
        description = parts[0]
        prerequisites = parts[1]

    # remove noise
    noise = [
        "Course Description:",
        "Learning Activities:",
        "Grade Mode:"
    ]

    for n in noise:
        description = description.replace(n, "")

    return clean(description), clean(prerequisites)


# ----------------------------
# GET SUBJECT LINKS
# ----------------------------
def get_subject_links():
    res = requests.get(SUBJECTS_URL, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    links = []

    for a in soup.select("a"):
        href = a.get("href", "")
        if "/courses-subject-code/" in href and href.count("/") > 2:
            full_url = BASE_URL + href
            subject_name = clean(a.text)

            links.append((subject_name, full_url))

    return list(set(links))


# ----------------------------
# SCRAPE ONE SUBJECT
# ----------------------------
def scrape_subject(subject_name, url):
    res = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    courses = []

    # -----------------------------
    # LAYER 1: STRUCTURED BLOCKS
    # -----------------------------
    blocks = soup.find_all("div", class_="courseblock")

    if blocks:
        for b in blocks:
            # --- Get title element ---
            title_el = b.find(["p", "strong", "h3"])
            if not title_el:
                continue

            title_text = clean(title_el.get_text(" ", strip=True))

            match = re.match(r"([A-Z]{2,4}\s*\d{1,3}[A-Z]?)\s*[—-]\s*(.+)", title_text)
            if not match:
                continue

            code, name = match.groups()

            # --- Get full block text, strip the title line ---
            full_text = clean(b.get_text(" ", strip=True))
            if title_text in full_text:
                full_text = full_text.replace(title_text, "", 1).strip()

            # --- Remove noise prefixes ---
            for noise in ["Course Description:", "Learning Activities:", "Grade Mode:"]:
                full_text = full_text.replace(noise, "")
            full_text = clean(full_text)

            # --- Split description from prerequisites ---
            if "Prerequisite" in full_text:
                parts = full_text.split("Prerequisite", 1)
                description = clean(parts[0])
                prerequisites = clean("Prerequisite" + parts[1])
            else:
                description = full_text
                prerequisites = ""

            # --- Trim description at stop tokens ---
            for stop in STOP_TOKENS:
                if stop in description:
                    description = description.split(stop)[0]
            description = clean(description)

            courses.append({
                "School Name": "University of California, Davis",
                "Type": "Public University",
                "Program Name": subject_name,
                "Credential": "",
                "Course Code": clean(code),
                "Course Name": clean(name),
                "Description": description,
                "Prerequisites": prerequisites
            })

        return courses

    # -----------------------------
    # LAYER 2: TEXT FALLBACK
    # -----------------------------
    text = clean(soup.get_text(" "))

    pattern = re.compile(
        r"([A-Z]{2,4}\s*\d{1,3}[A-Z]?)\s*[—-]\s*(.+?)(?=[A-Z]{2,4}\s*\d{1,3}[A-Z]?\s*[—-]|$)",
        re.DOTALL
    )

    for code, block in pattern.findall(text):
        block = clean(block)

        # Strip noise
        for noise in ["Course Description:", "Learning Activities:", "Grade Mode:"]:
            block = block.replace(noise, "")
        block = clean(block)

        if "Prerequisite" in block:
            parts = block.split("Prerequisite", 1)
            description = clean(parts[0])
            prerequisites = clean("Prerequisite" + parts[1])
        else:
            description = block
            prerequisites = ""

        # Trim description at stop tokens
        for stop in STOP_TOKENS:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "School Name": "University of California, Davis",
            "Type": "Public University",
            "Program Name": subject_name,
            "Credential": "",
            "Course Code": clean(code),
            "Course Name": "",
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

    all_courses = []

    for subject_name, url in subject_links:
        print(f"Scraping {subject_name}...")

        try:
            courses = scrape_subject(subject_name, url)
            all_courses.extend(courses)

            print(f"  → {len(courses)} courses found")

            time.sleep(0.8)

        except Exception as e:
            print(f"Error: {url} -> {e}")

    # -------------------------
    # SAVE CSV
    # -------------------------
    with open("ucdavis_courses.csv", "w", newline="", encoding="utf-8") as f:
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

    print(f"\nSaved {len(all_courses)} courses to ucdavis_courses.csv")


if __name__ == "__main__":
    main()