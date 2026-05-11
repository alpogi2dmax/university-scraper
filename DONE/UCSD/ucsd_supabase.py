import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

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

    links = []
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if "courses/" in href and href.endswith(".html") and "index" not in href:
            if href.startswith("http"):
                full_url = href
            elif href.startswith("/"):
                full_url = BASE_URL + href
            else:
                full_url = BASE_URL + "/courses/" + href.split("courses/")[-1]

            parent = a.find_parent("p")
            if parent:
                full_line = clean(parent.get_text(" ", strip=True))
                subject_name = clean(full_line.split("[")[0])
            else:
                subject_name = clean(a.text)

            if subject_name:
                links.append((subject_name, full_url))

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

            body = paragraphs[i + 1] if i + 1 < len(paragraphs) else ""

            if "Prerequisite" not in body and i + 2 < len(paragraphs):
                next_p = paragraphs[i + 2]
                if not course_header.match(next_p) and "Prerequisite" in next_p:
                    body = body + " " + next_p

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
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs
            })

        i += 1

    return courses, subject_name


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
    course_links = get_course_links()
    print(f"Found {len(course_links)} departments")

    school_id = upsert_school(
        name="University of California, San Diego",
        school_type="Public University",
        catalog_url=INDEX_URL
    )

    all_courses = []

    for index_name, url in course_links:
        print(f"Scraping {index_name}...")

        try:
            courses, subject_name = scrape_department(index_name, url)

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

    link_prerequisites()

    print(f"\nDone. {len(all_courses)} total courses in database.")


if __name__ == "__main__":
    main()