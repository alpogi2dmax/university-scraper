"""
North Carolina State University — Course Catalog → Supabase
Catalog: https://catalog.ncsu.edu/course-descriptions/
System:  Custom static HTML (plain requests, no JS needed)

Schema (matches existing project DB):
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python3 ncstate_supabase.py test   ← first 3 subjects, no DB writes
    python3 ncstate_supabase.py        ← full run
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

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE        = "https://catalog.ncsu.edu"
INDEX_URL   = f"{BASE}/course-descriptions/"
SCHOOL_NAME = "North Carolina State University"
SCHOOL_TYPE = "Public University"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

CODE_RE = re.compile(r"^[A-Z]{1,6}(?:/[A-Z]{1,6})*\s+\d{3}", re.ASCII)


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{1,5}\s+\d{3,4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── scraping ──────────────────────────────────────────────────────────────────

def get_subject_links() -> list[tuple[str, str]]:
    """Returns [(subject_name, full_url), ...] from the course descriptions index."""
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if not re.search(r"^/course-descriptions/[a-z0-9_-]+/$", href):
            continue
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)
        raw = clean(a.get_text())
        name = re.sub(r"\s*\([^)]+\)\s*$", "", raw).strip() or raw
        subjects.append((name, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_url: str) -> list[dict]:
    """
    Scrape one subject page. Returns list of course dicts ready for Supabase.

    Structure:
      <div class="cols noindent">   ← course header: code + title
      <div class="noindent">        ← sibling(s): description + prereqs
    """
    for attempt in range(3):
        try:
            resp = SESSION.get(subject_url, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                raise
            time.sleep((attempt + 1) * 3)

    soup = BeautifulSoup(resp.text, "html.parser")
    content = soup.select_one("div#textcontainer") or soup.find("main") or soup.body
    header_divs = content.select("div.cols.noindent") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for header in header_divs:
        strongs = header.find_all("strong")
        if len(strongs) < 2:
            continue

        code_text = clean(strongs[0].get_text())
        if not CODE_RE.match(code_text):
            continue

        primary_code = clean(code_text.split("/")[0])
        if primary_code in seen_codes:
            continue
        seen_codes.add(primary_code)

        name = clean(strongs[1].get_text())
        name = re.sub(r"\s*\([\d\s\-–]+credit hours?\)\s*$", "", name, flags=re.IGNORECASE).strip()

        # Collect all sibling divs until next course header
        all_text_parts = []
        sib = header.find_next_sibling()
        while sib:
            if sib.name == "div" and "cols" in (sib.get("class") or []) and "noindent" in (sib.get("class") or []):
                break
            all_text_parts.append(clean(sib.get_text(" ")))
            sib = sib.find_next_sibling()

        full_text = " ".join(all_text_parts)
        full_text = re.sub(r"^\s*\([\d\s\-–]+credit hours?\)\s*", "", full_text, flags=re.IGNORECASE)
        full_text = clean(full_text)

        # Split description from prereqs
        description = full_text
        prereqs = ""

        prereq_labels = [
            "Prerequisite:", "Prerequisites:",
            "Corequisite:", "Corequisites:",
            "Prerequisite/Corequisite:", "Prerequisites/Corequisites:",
            "Co-requisite:", "P:",
        ]

        earliest_pos = len(full_text)
        earliest_label = ""
        for label in prereq_labels:
            pos = full_text.find(label)
            if 0 <= pos < earliest_pos:
                earliest_pos = pos
                earliest_label = label

        if earliest_label:
            description = clean(full_text[:earliest_pos])
            req_raw = full_text[earliest_pos + len(earliest_label):]
            for stop in [
                r"Typically offered", r"This course is offered",
                r"GEP ", r"Credit (is )?not allowed",
                r"Students cannot", r"Restriction:", r"\*",
            ]:
                m = re.search(stop, req_raw, re.IGNORECASE)
                if m:
                    req_raw = req_raw[:m.start()]
            prereqs = extract_prereqs(req_raw)

        for pattern in [
            r"\s*Typically offered.*$",
            r"\s*This course is offered.*$",
            r"\s*GEP .*$",
            r"\s*Credit is not allowed.*$",
            r"\s*Restriction:.*$",
        ]:
            description = re.sub(pattern, "", description, flags=re.IGNORECASE).strip()

        description = clean(description)

        # Per-course URL: subject page + anchor of the course code slug
        slug = primary_code.replace(" ", "")   # "ACC 200" → "ACC200"
        course_url = f"{subject_url}#{slug}"

        courses.append({
            "code":          primary_code,
            "name":          name,
            "description":   description,
            "prerequisites": prereqs,
            "url":           course_url,
        })

    return courses


# ── supabase helpers ──────────────────────────────────────────────────────────

def upsert_school(name: str, school_type: str, catalog_url: str) -> str:
    res = supabase.table("schools").select("id").eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": name, "type": school_type, "catalog_url": catalog_url}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id: str, name: str, url: str = "", credential: str = "") -> str:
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
        {"school_id": school_id, "name": name, "credential": credential, "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(
    program_id: str, code: str, name: str,
    description: str, prerequisites: str, url: str,
) -> str:
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", code)
        .execute()
    )
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("courses").insert(
        {
            "program_id":    program_id,
            "code":          code,
            "name":          name,
            "description":   description,
            "prerequisites": prerequisites,
            "url":           url,
        }
    ).execute()
    return res.data[0]["id"]


# ── test mode ─────────────────────────────────────────────────────────────────

def test() -> None:
    print("Fetching subject index…")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects total — testing first 3\n")

    for subj_name, url in subjects[:3]:
        print(f"Subject: {subj_name}")
        print(f"URL:     {url}")
        try:
            courses = scrape_subject(subj_name, url)
            print(f"Courses: {len(courses)}")
            for c in courses[:3]:
                print(
                    f"  {c['code']:15s} | {c['name'][:45]:45s} | "
                    f"prereqs: {c['prerequisites'] or '—'}"
                )
                print(f"  {'':15s}   url: {c['url']}")
        except Exception as exc:
            print(f"  ERROR: {exc}")
        print()
        time.sleep(0.6)


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Fetching subject index…")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects\n")

    school_id = upsert_school(
        name=SCHOOL_NAME,
        school_type=SCHOOL_TYPE,
        catalog_url=INDEX_URL,
    )
    print(f"School ID: {school_id}\n")

    program_cache: dict[str, str] = {}
    total_courses = 0

    for i, (subj_name, subj_url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {subj_name}…", end=" ", flush=True)
        try:
            courses = scrape_subject(subj_name, subj_url)

            if not courses:
                print("0 courses, skipping")
                time.sleep(0.4)
                continue

            # Upsert program (subject = program, URL = subject page)
            if subj_name not in program_cache:
                program_cache[subj_name] = upsert_program(
                    school_id=school_id,
                    name=subj_name,
                    url=subj_url,
                )
            program_id = program_cache[subj_name]

            for course in courses:
                upsert_course(
                    program_id=program_id,
                    code=course["code"],
                    name=course["name"],
                    description=course["description"],
                    prerequisites=course["prerequisites"],
                    url=course["url"],
                )

            total_courses += len(courses)
            print(f"{len(courses)} courses upserted")
            time.sleep(0.5)

        except Exception as exc:
            print(f"ERROR — {exc}")
            time.sleep(2)

    print(f"\n✅  Done! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()