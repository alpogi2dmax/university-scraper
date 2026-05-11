"""
University of South Carolina — Scrape → Supabase
Catalog: https://academicbulletins.sc.edu/undergraduate/course-descriptions/
Pattern: mirrors TAMU supabase script — scrape and upsert in one pass.

Program URL: the subject page itself, e.g.
  https://academicbulletins.sc.edu/undergraduate/course-descriptions/acct/

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python usc_supabase.py
"""

import requests
from bs4 import BeautifulSoup
import re
import time
import os
from urllib.parse import unquote
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE      = "https://academicbulletins.sc.edu"
INDEX_URL = f"{BASE}/undergraduate/course-descriptions/"

SCHOOL_NAME        = "University of South Carolina"
SCHOOL_TYPE        = "Public University"
SCHOOL_CATALOG_URL = INDEX_URL

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = text.replace("\u200b", "").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


# ── Scraping ──────────────────────────────────────────────────────────────────

def get_subject_urls():
    """
    Returns [(dept_name, dept_code, url), ...] from the index page.
    e.g. ("Accounting", "ACCT", "https://academicbulletins.sc.edu/.../acct/")
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.find_all("a", href=re.compile(r"/undergraduate/course-descriptions/[^/]+/$")):
        href = a["href"]
        if href.rstrip("/").endswith("course-descriptions"):
            continue
        full_url = BASE + href if href.startswith("/") else href
        label = clean(a.get_text())
        m = re.match(r"^(.+?)\s+\(([A-Z]{2,6})\)\s*$", label)
        if m:
            dept_name = clean(m.group(1))
            dept_code = clean(m.group(2))
        else:
            dept_name = label
            dept_code = ""

        if full_url not in seen:
            seen.add(full_url)
            subjects.append((dept_name, dept_code, full_url))

    return subjects


def scrape_subject(dept_name, dept_code, url):
    """
    USC Courseleaf structure per courseblock:
      span.detail-code     → course code
      span.detail-title    → course name (leading "- " stripped)
      div.courseblockextra → description (skip Carolina Core / metadata lines)
      div.section > div.section__content → prerequisites via bubblelink hrefs
    """
    try:
        resp = SESSION.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    courses = []

    blocks = soup.find_all("div", class_="courseblock")
    if not blocks:
        return []

    for block in blocks:
        # Code
        code_tag = block.find("span", class_=re.compile(r"detail-code"))
        code = clean(code_tag.get_text()) if code_tag else ""
        if not code:
            continue

        # Name
        name_tag = block.find("span", class_=re.compile(r"detail-title"))
        name = clean(name_tag.get_text()).lstrip("-").strip() if name_tag else ""

        # Description — first courseblockextra, skip metadata lines
        desc_parts = []
        for extra in block.find_all("div", class_="courseblockextra"):
            text = clean(extra.get_text(" "))
            if re.match(r"^(Carolina Core|Cross-listed|Note:|Credit)", text):
                continue
            if text:
                desc_parts.append(text)
        description = clean(" ".join(desc_parts))
        description = re.sub(r"\s+\.", ".", description)
        description = clean(description)

        # Prerequisites — bubblelink hrefs in div.section__content
        prereq_codes = []
        for section in block.find_all("div", class_="section"):
            content = section.find("div", class_="section__content")
            if not content:
                continue
            label = content.find("strong")
            if not label:
                continue
            if not re.search(r"[Pp]rerequisite|[Cc]orequisite", clean(label.get_text())):
                continue
            for a in content.find_all("a", class_="bubblelink"):
                href = a.get("href", "")
                m = re.search(r"[?&]P=([^&]+)", href)
                if m:
                    c = clean(unquote(m.group(1)))
                    if c and c != code and c not in prereq_codes:
                        prereq_codes.append(c)

        prereqs = ", ".join(prereq_codes)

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
    print("Step 1: Collecting subject URLs...")
    subjects = get_subject_urls()
    print(f"  Found {len(subjects)} subjects\n")

    school_id = upsert_school(SCHOOL_NAME, SCHOOL_TYPE, SCHOOL_CATALOG_URL)
    print(f"School id: {school_id}\n")

    program_cache = {}  # dept_name -> program_id
    total  = 0
    errors = 0

    for i, (dept_name, dept_code, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] {dept_code} - {dept_name}")

        try:
            courses = scrape_subject(dept_name, dept_code, url)
        except Exception as e:
            print(f"  ERROR scraping {url}: {e}")
            errors += 1
            time.sleep(2)
            continue

        if not courses:
            print(f"  → 0 courses, skipping")
            continue

        # Upsert program — URL is the subject page itself
        if dept_name not in program_cache:
            try:
                pid = upsert_program(school_id, dept_name, url=url)
                program_cache[dept_name] = pid
                print(f"  Program: '{dept_name}' (id={pid})")
            except Exception as e:
                print(f"  ERROR upserting program '{dept_name}': {e}")
                errors += 1
                continue

        program_id = program_cache[dept_name]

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