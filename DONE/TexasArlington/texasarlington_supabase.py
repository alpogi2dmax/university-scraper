import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE = "https://catalog.uta.edu"
INDEX_URL = f"{BASE}/coursedescriptions/"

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
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{4})\b", text)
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

    for a in soup.select("a[href*='/coursedescriptions/']"):
        href = a.get("href", "")
        if re.search(r"/coursedescriptions/[a-z0-9]+/$", href):
            full_url = BASE + href if href.startswith("/") else href
            name_text = clean(a.get_text())
            name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    courses = []

    for block in soup.select("div.courseblock"):
        title_el = block.select_one("p.courseblocktitle, .cb_title")
        if not title_el:
            continue

        title_text = clean(title_el.get_text(" "))
        m = re.match(
            r"^([A-Z]{2,6}\s+\d{4}[A-Z]?)\.\s+(.+?)\.\s+[\d\-]+\s+Hours?\.",
            title_text
        )
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2)).title()

        desc_el = block.select_one("p.courseblockdesc, .cb_desc")
        if desc_el:
            full_desc = clean(desc_el.get_text(" "))
        else:
            parts = []
            for p in block.find_all("p"):
                t = clean(p.get_text(" "))
                if t and t != title_text:
                    parts.append(t)
            full_desc = " ".join(parts)

        full_desc = re.sub(r"\(TCCN\s*=\s*[A-Z]+\s+\d+\)\s*", "", full_desc).strip()

        description = full_desc
        prereqs = ""
        for label in ["Prerequisite:", "Prerequisites:", "Prerequisite/Corequisite:",
                       "Prerequisites/Corequisites:", "Corequisite:", "Corequisites:"]:
            if label in full_desc:
                parts = full_desc.split(label, 1)
                description = clean(parts[0])
                prereq_text = parts[1].split(".")[0]
                prereqs = extract_prereq_codes(prereq_text, current_code=code)
                break

        for stop in ["Credit will not", "Credit cannot", "May not be taken",
                     "May be repeated", "Note:"]:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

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
        name="University of Texas at Arlington",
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
            time.sleep(0.4)

        except Exception as e:
            print(f"  Error: {url} -> {e}")
            time.sleep(1)

    print(f"\nDone. {len(all_courses)} total courses inserted.")


if __name__ == "__main__":
    main()