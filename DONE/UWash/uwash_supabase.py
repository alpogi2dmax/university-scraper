"""
University of Washington — Scrape → Supabase
Catalog: https://www.washington.edu/students/crscat/
Pattern: mirrors TAMU supabase script — scrape and upsert in one pass.

Program URL: the subject HTML page itself, e.g.
  https://www.washington.edu/students/crscat/cse.html

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python uw_supabase.py
"""

import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE      = "https://www.washington.edu"
INDEX_URL = f"{BASE}/students/crscat/"

SCHOOL_NAME        = "University of Washington"
SCHOOL_TYPE        = "Public University"
SCHOOL_CATALOG_URL = INDEX_URL

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    # UW format: "MATH 124", "CSE 142", "Q SCI 291", "B MATH 144"
    codes = re.findall(r"\b([A-Z][A-Z &]{0,8}?\s+\d{3}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── Scraping ──────────────────────────────────────────────────────────────────

def get_subject_links():
    """
    Returns [(subject_name, url), ...] from the course catalog index.
    e.g. ("Computer Science", "https://www.washington.edu/students/crscat/cse.html")
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if re.match(r"^[a-z][a-z0-9]+\.html$", href) and "glossary" not in href:
            full_url = f"{BASE}/students/crscat/{href}"
            name_text = clean(a.get_text())
            name = re.sub(r"\s*\([^)]+\)$", "", name_text).strip()
            if name and full_url not in seen:
                seen.add(full_url)
                subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name, url):
    """
    Fetch a subject page and return list of course dicts.
    UW uses <p><b>CODE ### Name (credits) attrs</b> description...</p>
    """
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    courses = []

    body = soup.find("body")
    if not body:
        return courses

    course_header = re.compile(
        r"^([A-Z][A-Z &/]{0,10}?\s+\d{3}[A-Z]?)\s+(.+?)\s+\([\d\s\-,/]+\)"
    )

    for p in body.find_all("p"):
        b = p.find("b")
        if not b:
            continue

        header_text = clean(b.get_text())
        m = course_header.match(header_text)
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2))

        full_text = clean(p.get_text(" "))
        if header_text in full_text:
            body_text = full_text[full_text.index(header_text) + len(header_text):].strip()
        else:
            body_text = full_text

        body_text = re.sub(r"View course details in MyPlan:.*$", "", body_text).strip()

        prereqs = ""
        prereq_split = re.split(r"[Pp]rerequisite[s]?\s*:", body_text, maxsplit=1)
        if len(prereq_split) > 1:
            prereq_text = prereq_split[1]
            prereq_text = re.split(r"\b(Offered|Credit|Note|Recommended|Instructor)", prereq_text)[0]
            prereqs = extract_prereq_codes(prereq_text, current_code=code)
            description = clean(prereq_split[0])
        else:
            description = body_text

        for stop in ["Offered:", "Credit/no-credit", "Credit does not apply",
                     "View course details", "Recommended:"]:
            if stop in description:
                description = description.split(stop)[0]
        description = clean(description)

        courses.append({
            "code":          code,
            "name":          name,
            "description":   description,
            "prerequisites": prereqs,
        })

    return courses


# ── Supabase helpers (TAMU pattern) ──────────────────────────────────────────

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
        if url:
            supabase.table("programs").update({"url": url}).eq("id", res.data[0]["id"]).execute()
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


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Step 1: Collecting subject links...")
    subjects = get_subject_links()
    print(f"  Found {len(subjects)} subjects\n")

    school_id = upsert_school(SCHOOL_NAME, SCHOOL_TYPE, SCHOOL_CATALOG_URL)
    print(f"School id: {school_id}\n")

    program_cache = {}  # subject_name -> program_id
    total  = 0
    errors = 0

    for i, (subject_name, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] {subject_name}")

        try:
            courses = scrape_subject(subject_name, url)
        except Exception as e:
            print(f"  ERROR scraping {url}: {e}")
            errors += 1
            time.sleep(2)
            continue

        if not courses:
            print(f"  → 0 courses, skipping")
            continue

        # Upsert program — URL is the subject page itself
        if subject_name not in program_cache:
            try:
                pid = upsert_program(school_id, subject_name, url=url)
                program_cache[subject_name] = pid
                print(f"  Program upserted: '{subject_name}' (id={pid})")
            except Exception as e:
                print(f"  ERROR upserting program '{subject_name}': {e}")
                errors += 1
                continue

        program_id = program_cache[subject_name]

        for position, course in enumerate(courses):
            try:
                course_id = upsert_course(
                    program_id,
                    course["code"],
                    course["name"],
                    course["description"],
                    course["prerequisites"],
                )
                upsert_program_course(program_id, course_id, position)
                total += 1
            except Exception as e:
                print(f"  ERROR upserting course {course['code']}: {e}")
                errors += 1

        print(f"  → {len(courses)} courses upserted")
        time.sleep(0.5)

    print(f"\nDone! {total} courses upserted, {errors} errors.")
    print(f"Programs: {len(program_cache)}")


if __name__ == "__main__":
    main()