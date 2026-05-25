"""
URI — Supplemental Uploader for Missing Departments
Uploads the depts that were skipped in the first run due to stale URLs.

Run:
    python3 uri_supabase_patch.py --test   # no DB writes
    python3 uri_supabase_patch.py          # upload
"""

import requests
from bs4 import BeautifulSoup
import re
import time
import sys
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
BASE        = "https://web.uri.edu"
SCHOOL_NAME = "University of Rhode Island"

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
})

# ── Corrected / newly found department URLs ───────────────────────────────────
# Only depts that were skipped in the first run and have confirmed kuali blocks

DEPT_URLS = {
    "Chemistry":                f"{BASE}/chemistry/academics/course-descriptions/",
    "Civil and Environmental Engineering": f"{BASE}/cve/academics/course-descriptions/",
    "Dance":                    f"{BASE}/theatre/academics/course-descriptions/",
    "French":                   f"{BASE}/languages/academics/french/course-descriptions/",
    "German":                   f"{BASE}/languages/academics/german/course-descriptions/",
    "Chinese":                  f"{BASE}/languages/academics/chinese/course-descriptions/",
    "Marine Biology":           f"{BASE}/bio/academics/bs-in-biological-sciences/course-descriptions/",
    "Music":                    f"{BASE}/music/academics/course-descriptions/",
    "Natural Resources Science": f"{BASE}/nrs/academics/environmental-science-and-management/course-descriptions/",
    "Nursing":                  f"{BASE}/nursing/academics/course-descriptions/",
}

# Subject code prefix per dept for filtering
DEPT_PREFIX = {
    "Chemistry":                            "CHM",
    "Civil and Environmental Engineering":  "CVE",
    "Dance":                                "DAN",
    "French":                               "FRN",
    "German":                               "GER",
    "Chinese":                              "CHN",
    "Marine Biology":                       "MAR",
    "Music":                                "MUS",
    "Natural Resources Science":            "NRS",
    "Nursing":                              "NUR",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3}[A-Z]?)\b", text)
    for m in re.finditer(r"\b([A-Z]{2,6})(\d{3}[A-Z]?)\b", text):
        codes.append(f"{m.group(1)} {m.group(2)}")
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_desc_prereq(raw, course_code):
    raw = re.sub(r"^\([\d\-]+ crs?\.?\)\s*", "", raw).strip()
    prereqs     = ""
    description = raw
    pre_split   = re.split(r"\bPre(?:requisite)?s?\s*:", raw, maxsplit=1)
    if len(pre_split) > 1:
        description     = clean(pre_split[0])
        prereq_sentence = re.split(r"\.\s+[A-Z]", pre_split[1])[0]
        prereqs         = extract_prereq_codes(prereq_sentence, current_code=course_code)
    for stop in ["(Lec.", "(Lab.", "(Seminar)", "S/U only",
                 "May be repeated", "Not open to", "Cross-listed", "(Online)"]:
        if stop in description:
            description = description.split(stop)[0]
    return clean(description), prereqs


def scrape_dept(dept_name, url, prefix):
    try:
        resp = SESSION.get(url, timeout=25, allow_redirects=True)
        if resp.status_code != 200:
            print(f"  HTTP {resp.status_code}")
            return []
    except Exception as e:
        print(f"  ERROR: {e}")
        return []

    soup   = BeautifulSoup(resp.text, "html.parser")
    blocks = soup.find_all("div", class_="uri-kuali-course")

    courses = []
    for block in blocks:
        code_tag = block.find("span", class_="uri-kuali-course-code")
        if not code_tag:
            continue
        course_code = clean(code_tag.get_text())
        if prefix and not course_code.startswith(prefix):
            continue
        name_tag    = block.find("h3", class_="uri-kuali-course-title")
        course_name = clean(name_tag.get_text()) if name_tag else ""
        desc_tag    = block.find("p", class_="uri-kuali-course-description")
        raw         = clean(desc_tag.get_text()) if desc_tag else ""
        description, prereqs = parse_desc_prereq(raw, course_code)
        courses.append({
            "code": course_code, "name": course_name,
            "description": description, "prerequisites": prereqs,
            "url": url,
        })
    return courses


# ── Supabase helpers ──────────────────────────────────────────────────────────

def get_school_id():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if not res.data:
        raise ValueError(f"School '{SCHOOL_NAME}' not found in DB — run main uploader first")
    return res.data[0]["id"]


def upsert_program(school_id, name, url):
    res = (
        supabase.table("programs")
        .select("id")
        .eq("school_id", school_id)
        .eq("name", name)
        .execute()
    )
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": "", "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, course):
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", course["code"])
        .execute()
    )
    if res.data:
        return
    supabase.table("courses").insert({
        "program_id":    program_id,
        "code":          course["code"],
        "name":          course["name"],
        "description":   course["description"],
        "prerequisites": course["prerequisites"],
        "url":           course["url"],
    }).execute()


# ── Test ──────────────────────────────────────────────────────────────────────

def test():
    for dept_name, url in DEPT_URLS.items():
        prefix = DEPT_PREFIX.get(dept_name, "")
        print(f"\n=== {dept_name} ({prefix}) ===")
        courses = scrape_dept(dept_name, url, prefix)
        print(f"  {len(courses)} courses")
        for c in courses[:3]:
            print(f"  {c['code']:12s} | {c['name'][:40]:40s}")
            print(f"               desc:    {c['description'][:80]}")
            print(f"               prereqs: {c['prerequisites'] or '-'}")
        time.sleep(0.5)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    school_id = get_school_id()
    print(f"School ID: {school_id}\n")

    total_courses = 0
    n = len(DEPT_URLS)

    for i, (dept_name, url) in enumerate(DEPT_URLS.items(), 1):
        prefix = DEPT_PREFIX.get(dept_name, "")
        print(f"[{i:2d}/{n}] {dept_name} ({prefix})...", end=" ", flush=True)
        try:
            courses = scrape_dept(dept_name, url, prefix)
            if not courses:
                print("0 courses, skipping")
                time.sleep(0.3)
                continue

            program_id = upsert_program(school_id, dept_name, url)
            for course in courses:
                upsert_course(program_id, course)
                total_courses += 1

            print(f"{len(courses)} courses upserted")
            time.sleep(0.4)

        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total_courses:,} additional courses upserted to Supabase.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()