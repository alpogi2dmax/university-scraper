"""
West Virginia University — Course Catalog → Supabase
Catalog: http://catalog.wvu.edu/undergraduate/courses/
System:  Courseleaf single-page catalog (plain requests, no JS)

Schema:
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Note: Program name = subject code prefix (e.g. "A&VS", "CS", "MATH")
A cleanup script can update these to full names later.

Run:
    python3 wvu_supabase.py test   ← first 50 courses, no DB writes
    python3 wvu_supabase.py        ← full run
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

BASE       = "http://catalog.wvu.edu"
COURSE_URL = f"{BASE}/undergraduate/courses/"
SCHOOL_NAME = "West Virginia University"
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

CODE_RE  = re.compile(r"^([A-Z][A-Z&/]{0,6}\s+\d{3}[A-Z]?)\.\s+(.+?)\.\s+[\d,\-–\s]+Hours?\.$", re.IGNORECASE)
CODE_RE2 = re.compile(r"^([A-Z][A-Z&/]{0,6}\s+\d{3}[A-Z]?)\.\s+(.+)", re.IGNORECASE)


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def get_subject(code: str) -> str:
    parts = code.split()
    return parts[0] if parts else ""


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    for stop in ["or consent", "or permission", "Corequisite", "Note:", "Note "]:
        if stop.lower() in text.lower():
            idx = text.lower().index(stop.lower())
            text = text[:idx]
    codes = re.findall(r"\b([A-Z][A-Z&/]{0,5}\s+\d{3}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── scraping ──────────────────────────────────────────────────────────────────

def scrape_courses() -> list[dict]:
    """Parse all courses from the single WVU undergraduate courses page."""
    resp = SESSION.get(COURSE_URL, timeout=60)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    content = (
        soup.select_one("div#textcontainer")
        or soup.select_one("div.page-content")
        or soup.find("main")
        or soup.body
    )

    courses: list[dict] = []
    seen_codes: set[str] = set()
    all_p = content.find_all("p") if content else []

    i = 0
    while i < len(all_p):
        p = all_p[i]
        strong = p.find("strong")
        if not strong:
            i += 1
            continue

        title_text = clean(strong.get_text())

        m = CODE_RE.match(title_text)
        if not m:
            m2 = CODE_RE2.match(title_text)
            if not m2:
                i += 1
                continue
            code_raw = clean(m2.group(1))
            rest     = clean(m2.group(2))
            name_m   = re.match(r"^(.+?)\.\s+[\d,\-–\s]+Hours?\.$", rest, re.IGNORECASE)
            name     = clean(name_m.group(1)) if name_m else rest.split(".")[0].strip()
        else:
            code_raw = clean(m.group(1))
            name     = clean(m.group(2))

        if not re.match(r"^[A-Z][A-Z&/]{0,6}\s+\d{3}", code_raw):
            i += 1
            continue

        if code_raw in seen_codes:
            i += 1
            continue
        seen_codes.add(code_raw)

        subject = get_subject(code_raw)

        # Collect description paragraphs
        p_text = clean(p.get_text(" ").replace(strong.get_text(), "", 1))
        desc_parts = [p_text] if p_text and len(p_text) > 3 else []

        j = i + 1
        while j < len(all_p):
            nxt = all_p[j]
            nxt_strong = nxt.find("strong")
            if nxt_strong:
                nxt_title = clean(nxt_strong.get_text())
                if CODE_RE2.match(nxt_title) and re.match(
                    r"^[A-Z][A-Z&/]{0,6}\s+\d{3}", nxt_title
                ):
                    break
            nxt_text = clean(nxt.get_text(" "))
            if nxt_text:
                desc_parts.append(nxt_text)
            j += 1

        full_text = clean(" ".join(desc_parts))

        # Split PR: from description
        description = full_text
        prereqs     = ""

        if "PR:" in full_text:
            before, _, after = full_text.partition("PR:")
            before = clean(before)
            m_split = re.search(r"\.\s*([A-Z][a-z])", after)
            if m_split:
                prereq_raw  = after[:m_split.start() + 1]
                desc_after  = clean(after[m_split.start() + 2:])
                description = (before + " " + desc_after).strip() if before else desc_after
            else:
                prereq_raw  = after
                description = before
            prereqs = extract_prereqs(prereq_raw)
        elif "Prerequisite:" in full_text or "Prerequisites:" in full_text:
            for label in ["Prerequisites:", "Prerequisite:"]:
                if label in full_text:
                    before, _, after = full_text.partition(label)
                    description = clean(before)
                    prereqs = extract_prereqs(after.split(".")[0])
                    break

        description = clean(description)

        # Per-course URL: anchor on the courses page
        slug = code_raw.replace(" ", "").replace("&", "").replace("/", "")
        course_url = f"{COURSE_URL}#{slug}"

        courses.append({
            "code":          code_raw,
            "name":          name,
            "subject":       subject,
            "description":   description,
            "prerequisites": prereqs,
            "url":           course_url,
        })

        i = j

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
    print(f"Fetching {COURSE_URL}...")
    courses = scrape_courses()
    print(f"Found {len(courses)} courses total — showing first 10\n")
    for c in courses[:10]:
        print(
            f"  {c['code']:15s} | {c['name'][:40]:40s} | "
            f"prereqs: {c['prerequisites'][:40] or '-'}"
        )
        print(f"  {'':15s}   url: {c['url']}")
    print(f"\nTEST COMPLETE — {len(courses)} courses (not saved)")


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print(f"Fetching {COURSE_URL}...")
    courses = scrape_courses()
    print(f"Found {len(courses)} courses\n")

    school_id = upsert_school(
        name=SCHOOL_NAME,
        school_type=SCHOOL_TYPE,
        catalog_url=COURSE_URL,
    )
    print(f"School ID: {school_id}\n")

    program_cache: dict[str, str] = {}
    total_courses = 0

    for i, course in enumerate(courses, 1):
        subject = course["subject"]
        code    = course["code"]
        print(f"[{i:4d}/{len(courses)}] {code:15s} {course['name'][:35]}...",
              end=" ", flush=True)
        try:
            # Program = subject code (e.g. "A&VS", "CS")
            if subject not in program_cache:
                prog_url = f"{COURSE_URL}#{subject.replace('&','').replace('/','')}"
                program_cache[subject] = upsert_program(
                    school_id=school_id,
                    name=subject,
                    url=prog_url,
                )
            program_id = program_cache[subject]

            upsert_course(
                program_id=program_id,
                code=course["code"],
                name=course["name"],
                description=course["description"],
                prerequisites=course["prerequisites"],
                url=course["url"],
            )

            total_courses += 1
            print(f"ok  prereqs: {course['prerequisites'][:35] or '-'}")

        except Exception as exc:
            print(f"ERROR - {exc}")
            time.sleep(1)

    print(f"\n✅  Done! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()