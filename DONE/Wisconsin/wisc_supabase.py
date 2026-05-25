import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE = "https://guide.wisc.edu"
INDEX_URL = f"{BASE}/courses/"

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
    codes = re.findall(r"\b([A-Z][A-Z&\s]{1,10}?\s+\d{3})\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()
    for a in soup.select("a[href^='/courses/']"):
        href = a["href"]
        if href.count("/") == 3 and href != "/courses/":
            name = re.sub(r"\s*\([^)]+\)$", "", clean(a.get_text())).strip()
            full_url = BASE + href
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))
    return subjects


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []
    for block in soup.select("div.courseblock"):
        title_el = block.select_one("p.courseblocktitle, h2.courseblocktitle, .cb_title")
        if not title_el:
            continue

        title_text = clean(title_el.get_text(" "))
        m = re.match(
            r"^([A-Z][A-Z&/\s]+?\d{3}\w?)\s*[—\-–]+\s*(.+?)(?:\s+\d+\s*credits?)?$",
            title_text, re.IGNORECASE
        )
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2))
        else:
            code = title_text
            name = ""

        desc_el = block.select_one("p.courseblockdesc, div.courseblockdesc, .cb_desc")
        description = clean(desc_el.get_text(" ")) if desc_el else ""

        prereqs = ""
        for p in block.find_all(["p", "div"]):
            text = clean(p.get_text(" "))
            if text.startswith("Requisites:"):
                prereq_text = text[len("Requisites:"):].strip()
                prereqs = extract_prereq_codes(prereq_text, current_code=code)
                break

        courses.append({
            "code": code,
            "name": name,
            "description": description,
            "prerequisites": prereqs,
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
        {"program_id": program_id, "code": code, "name": name,
         "description": description, "prerequisites": prerequisites}
    ).execute()
    return res.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    res = supabase.table("program_courses").select("id").eq("program_id", program_id).eq("course_id", course_id).execute()
    if res.data:
        return
    supabase.table("program_courses").insert(
        {"program_id": program_id, "course_id": course_id, "position": position}
    ).execute()


# ----------------------------
# MAIN
# ----------------------------
def main():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    school_id = upsert_school(
        name="University of Wisconsin-Madison",
        school_type="Public University",
        catalog_url=INDEX_URL
    )

    all_courses = []

    for i, (subject_name, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] Scraping {subject_name}...")

        try:
            courses = scrape_subject(subject_name, url)

            if not courses:
                print("  → 0 courses, skipping")
                continue

            program_id = upsert_program(school_id, subject_name, url=url)

            for position, course in enumerate(courses):
                course_id = upsert_course(
                    program_id=program_id,
                    code=course["code"],
                    name=course["name"],
                    description=course["description"],
                    prerequisites=course["prerequisites"],
                )
                upsert_program_course(program_id, course_id, position)
                all_courses.append(course)

            print(f"  → {len(courses)} courses upserted")
            time.sleep(0.5)

        except Exception as e:
            print(f"  Error: {url} -> {e}")
            time.sleep(1)

    print(f"\nDone. {len(all_courses)} total courses inserted.")


if __name__ == "__main__":
    main()