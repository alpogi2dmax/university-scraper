import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE_URL = "https://catalog.ucdavis.edu"
SUBJECTS_URL = f"{BASE_URL}/courses-subject-code/"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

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
# EXTRACT PREREQ COURSE CODES
# ----------------------------
def extract_prereq_codes(text):
    if not text:
        return ""
    codes = re.findall(r"[A-Z]{2,4}\s*\d{1,3}[A-Z]?", text)
    return ", ".join(codes)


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
            title_el = b.find(["p", "strong", "h3"])
            if not title_el:
                continue

            title_text = clean(title_el.get_text(" ", strip=True))

            match = re.match(r"([A-Z]{2,4}\s*\d{1,3}[A-Z]?)\s*[—-]\s*(.+)", title_text)
            if not match:
                continue

            code, name = match.groups()

            # Strip title from full block text
            full_text = clean(b.get_text(" ", strip=True))
            if title_text in full_text:
                full_text = full_text.replace(title_text, "", 1).strip()

            # Remove noise prefixes
            for noise in ["Course Description:", "Learning Activities:", "Grade Mode:"]:
                full_text = full_text.replace(noise, "")
            full_text = clean(full_text)

            # Split description from prerequisites
            if "Prerequisite" in full_text:
                parts = full_text.split("Prerequisite", 1)
                description = clean(parts[0])
                prerequisites = extract_prereq_codes(parts[1])
            else:
                description = full_text
                prerequisites = ""

            # Trim description at stop tokens
            for stop in STOP_TOKENS:
                if stop in description:
                    description = description.split(stop)[0]
            description = clean(description)

            courses.append({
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

        for noise in ["Course Description:", "Learning Activities:", "Grade Mode:"]:
            block = block.replace(noise, "")
        block = clean(block)

        if "Prerequisite" in block:
            parts = block.split("Prerequisite", 1)
            description = clean(parts[0])
            prerequisites = extract_prereq_codes(parts[1])
        else:
            description = block
            prerequisites = ""

        for stop in STOP_TOKENS:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "Course Code": clean(code),
            "Course Name": "",
            "Description": description,
            "Prerequisites": prerequisites
        })

    return courses


# ----------------------------
# SUPABASE UPSERT HELPERS
# ----------------------------
def upsert_school(name, school_type, catalog_url):
    res = supabase.table("schools").select("id").eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": name, "type": school_type, "catalog_url": catalog_url}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name, credential="", url=""):
    res = supabase.table("programs").select("id").eq("school_id", school_id).eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": credential, "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, code, name, description, prerequisites):
    res = supabase.table("courses").select("id").eq("program_id", program_id).eq("code", code).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("courses").insert(
        {"program_id": program_id, "code": code, "name": name, "description": description, "prerequisites": prerequisites}
    ).execute()
    return res.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    res = supabase.table("program_courses").select("id").eq("program_id", program_id).eq("course_id", course_id).execute()
    if res.data:
        return
    supabase.table("program_courses").insert(
        {"program_id": program_id, "course_id": course_id, "position": position}
    ).execute()


def link_prerequisites(all_courses):
    print("\nLinking prerequisites...")

    all_db_courses = supabase.table("courses").select("id, code").execute().data
    code_to_id = {row["code"]: row["id"] for row in all_db_courses}

    linked = 0
    for course in all_courses:
        if not course["Prerequisites"]:
            continue

        course_id = code_to_id.get(course["Course Code"])
        if not course_id:
            continue

        prereq_codes = [c.strip() for c in course["Prerequisites"].split(",")]

        for prereq_code in prereq_codes:
            prereq_id = code_to_id.get(prereq_code)
            if prereq_id and prereq_id != course_id:
                try:
                    res = supabase.table("course_prerequisites").select("id") \
                        .eq("course_id", course_id) \
                        .eq("prerequisite_course_id", prereq_id).execute()
                    if not res.data:
                        supabase.table("course_prerequisites").insert(
                            {"course_id": course_id, "prerequisite_course_id": prereq_id}
                        ).execute()
                        linked += 1
                        time.sleep(0.05)  # small delay to avoid overwhelming connection
                except Exception as e:
                    print(f"  Warning: failed to link {course['Course Code']} -> {prereq_code}: {e}")
                    time.sleep(1)  # longer pause on error before continuing
                    continue

    print(f"  → {linked} prerequisite links created")


# ----------------------------
# MAIN
# ----------------------------
def main():
    subject_links = get_subject_links()
    print(f"Found {len(subject_links)} subjects")

    school_id = upsert_school(
        name="University of California, Davis",
        school_type="Public University",
        catalog_url=SUBJECTS_URL
    )

    all_courses = []

    for subject_name, url in subject_links:
        print(f"Scraping {subject_name}...")

        try:
            courses = scrape_subject(subject_name, url)

            if not courses:
                print("  → 0 courses found, skipping")
                continue

            program_id = upsert_program(school_id, subject_name, url=url)

            for position, course in enumerate(courses):
                course_id = upsert_course(
                    program_id=program_id,
                    code=course["Course Code"],
                    name=course["Course Name"],
                    description=course["Description"],
                    prerequisites=course["Prerequisites"]
                )
                upsert_program_course(program_id, course_id, position)

                course["_db_id"] = course_id
                all_courses.append(course)

            print(f"  → {len(courses)} courses upserted")
            time.sleep(0.8)

        except Exception as e:
            print(f"  Error: {url} -> {e}")

    link_prerequisites(all_courses)

    print(f"\nDone. {len(all_courses)} total courses in database.")


if __name__ == "__main__":
    main()