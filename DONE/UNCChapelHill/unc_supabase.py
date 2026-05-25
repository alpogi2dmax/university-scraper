"""
University of North Carolina at Chapel Hill — Course Catalog → Supabase
Catalog: https://catalog.unc.edu/courses/
System:  Acalog static HTML (plain requests, no JS)

Schema (matches existing project DB):
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python3 unc_supabase.py test   ← first 3 subjects, no DB writes
    python3 unc_supabase.py        ← full run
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

BASE        = "https://catalog.unc.edu"
INDEX_URL   = f"{BASE}/courses/"
SCHOOL_NAME = "University of North Carolina at Chapel Hill"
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

CODE_RE = re.compile(r"^[A-Z]{2,5}(?:/[A-Z]{2,5})*\s+\d{3}[A-Z]?$", re.ASCII)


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
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── scraping ──────────────────────────────────────────────────────────────────

def get_subject_links() -> list[tuple[str, str]]:
    """Returns [(subject_name, full_url), ...] from the courses index."""
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if not re.search(r"^/courses/[a-z]+/$", href):
            continue
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)
        raw = clean(a.get_text())
        name = re.sub(r"\s*\([^)]+\)\s*$", "", raw).strip().title()
        subjects.append((name or raw, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_url: str) -> list[dict]:
    """
    Scrape one subject page. Returns list of course dicts ready for Supabase.

    Structure:
      div.courseblock → div.cols.noindent (header) + body text
      Full block text is split on "Requisites:" to extract prereqs.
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
    course_blocks = content.select("div.courseblock") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for block in course_blocks:
        # ── Header ────────────────────────────────────────────────────────────
        header = block.select_one("div.cols.noindent")
        if not header:
            continue

        header_text = clean(header.get_text(" "))

        # Parse "CODE NNN. Title. N Credits."
        m = re.match(
            r"^([A-Z]{2,5}(?:/[A-Z]{2,5})*\s+\d{3}[A-Z]?)\."
            r"\s+(.+?)\.\s+[\d\-–]+\s+Credits?\.?\s*$",
            header_text, re.IGNORECASE,
        )
        if not m:
            dot = header_text.find(". ")
            if dot == -1:
                continue
            code_raw = header_text[:dot].strip()
            rest = header_text[dot + 2:]
            name_m = re.match(r"^(.+?)\s+[\d\-–]+\s+Credits?\.?\s*$", rest, re.IGNORECASE)
            name = name_m.group(1).rstrip(".").strip() if name_m else rest.split(".")[0].strip()
        else:
            code_raw = m.group(1)
            name = m.group(2)

        primary_code = clean(code_raw.split("/")[0])
        if not CODE_RE.match(primary_code):
            continue
        if primary_code in seen_codes:
            continue
        seen_codes.add(primary_code)

        # ── Body: description + prereqs from full block text ──────────────────
        full_block_text = clean(block.get_text(" "))
        header_text_stripped = clean(header.get_text(" "))
        if header_text_stripped in full_block_text:
            remainder = full_block_text[
                full_block_text.index(header_text_stripped) + len(header_text_stripped):
            ]
        else:
            remainder = full_block_text
        remainder = clean(remainder)

        prereq_labels = [
            "Requisites:", "Prerequisite:", "Prerequisites:",
            "Pre- or corequisite:", "Corequisite:",
        ]
        earliest_pos = len(remainder)
        earliest_label = ""
        for label in prereq_labels:
            pos = remainder.find(label)
            if 0 <= pos < earliest_pos:
                earliest_pos = pos
                earliest_label = label

        if earliest_label:
            desc_part = remainder[:earliest_pos]
            req_part  = remainder[earliest_pos + len(earliest_label):]
            for stop in ["Grading Status:", "Repeat Rules:", "Make-up Work:",
                         "Special Instructions:", "Same as:", "Writing Intensive:"]:
                if stop in req_part:
                    req_part = req_part[:req_part.index(stop)]
            prereqs = extract_prereqs(req_part)
        else:
            desc_part = remainder
            prereqs = ""

        for stop in ["Rules & Requirements", "Grading Status:", "Repeat Rules:",
                     "IDEAs in Action Gen Ed:", "Make-up Work:", "Same as:"]:
            if stop in desc_part:
                desc_part = desc_part[:desc_part.index(stop)]

        description = clean(desc_part)
        description = re.sub(
            r"\s*Honors version available\.?\s*$", "", description,
            flags=re.IGNORECASE
        ).strip()

        # Per-course URL: subject page + anchor
        slug = primary_code.replace(" ", "")   # "COMP 110" → "COMP110"
        course_url = f"{subject_url}#{slug}"

        if primary_code and name:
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
                    f"  {c['code']:12s} | {c['name'][:45]:45s} | "
                    f"prereqs: {c['prerequisites'] or '—'}"
                )
                print(f"  {'':12s}   url: {c['url']}")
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