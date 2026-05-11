import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE_URL = "https://catalogue.uci.edu"
ALL_COURSES_URL = f"{BASE_URL}/allcourses/"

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
    codes = re.findall(r"[A-Z][A-Z0-9&/\s]{1,10}?\s+\d{1,3}[A-Z]?", text)
    cleaned = [clean(c) for c in codes if clean(c) != current_code]
    return ", ".join(cleaned)


# ----------------------------
# GET SUBJECT LINKS
# ----------------------------
def get_subject_links():
    res = requests.get(ALL_COURSES_URL, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    links = []
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if href.startswith("/allcourses/") and href.count("/") == 3:
            full_url = BASE_URL + href
            subject_name = clean(a.text)
            if subject_name:
                links.append((subject_name, full_url))

    return list(dict.fromkeys(links))  # dedupe preserving order


# ----------------------------
# SCRAPE ONE SUBJECT PAGE
# ----------------------------
def scrape_subject(subject_name, url):
    res = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(res.text, "html.parser")

    courses = []

    # UCI courses live in div.courseblock inside #courseinventorycontainer
    blocks = soup.select("div.courseblock")

    for block in blocks:
        code_el = block.select_one("span.detail-code")
        title_el = block.select_one("span.detail-title")
        desc_el = block.select_one("div.courseblockextra")
        prereq_el = block.select_one("span.detail-prereqs")

        if not code_el:
            continue

        code = re.sub(r"\.$", "", clean(code_el.get_text(" ", strip=True)))
        name = re.sub(r"\.$", "", clean(title_el.get_text(" ", strip=True))) if title_el else ""
        description = clean(desc_el.get_text(" ", strip=True)) if desc_el else ""
        prerequisites = extract_prereq_codes(
            prereq_el.get_text(" ", strip=True) if prereq_el else "",
            current_code=code
        )

        courses.append({
            "Course Code": code,
            "Course Name": name,
            "Description": description,
            "Prerequisites": prerequisites
        })

    return courses


# ----------------------------
# SUPABASE HELPERS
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


def link_prerequisites():
    print("\nLinking prerequisites...")

    all_db_courses = supabase.table("courses").select("id, code, prerequisites").execute().data
    code_to_id = {row["code"]: row["id"] for row in all_db_courses}

    linked = 0
    for course in all_db_courses:
        if not course.get("prerequisites"):
            continue

        course_id = course["id"]

        prereq_codes = [c.strip() for c in course["prerequisites"].split(",")]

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
                        time.sleep(0.05)
                except Exception as e:
                    print(f"  Warning: {course['code']} -> {prereq_code}: {e}")
                    time.sleep(1)
                    continue

    print(f"  → {linked} prerequisite links created")


# ----------------------------
# MAIN
# ----------------------------
def main():
    # link_prerequisites()

    subject_links = get_subject_links()
    print(f"Found {len(subject_links)} subjects")

    school_id = upsert_school(
        name="University of California, Irvine",
        school_type="Public University",
        catalog_url=ALL_COURSES_URL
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