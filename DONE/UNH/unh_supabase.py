"""
University of New Hampshire — Course Catalog → Supabase
Catalog: https://catalog.unh.edu/undergraduate/course-descriptions/
System:  Courseleaf static HTML (plain requests, no JS)

Schema:
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    python3 unh_supabase.py test   ← first 3 subjects, no DB writes
    python3 unh_supabase.py        ← full run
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

BASE        = "https://catalog.unh.edu"
INDEX_URL   = f"{BASE}/undergraduate/course-descriptions/"
SCHOOL_NAME = "University of New Hampshire"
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

CODE_RE = re.compile(r"^[A-Z]{1,6}\s+\d{3,4}[A-Z]?$", re.ASCII)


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
    for stop in ["Offered as", "Same as", "Also offered", "Note:",
                 "Equivalent(s):", "Mutual Exclusion:"]:
        if stop in text:
            text = text[:text.index(stop)]
    codes = re.findall(r"\b([A-Z]{1,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── scraping ──────────────────────────────────────────────────────────────────

def get_subject_links() -> list[tuple[str, str, str]]:
    """Returns [(subject_name, subject_code, full_url), ...]"""
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if not re.search(r"^/undergraduate/course-descriptions/[a-z0-9_-]+/?$", href):
            continue
        if not href.endswith("/"):
            href += "/"
        full_url = BASE + href
        if full_url in seen:
            continue
        seen.add(full_url)

        raw = clean(a.get_text())
        code_m = re.search(r"\(([A-Z]{1,6})\)", raw)
        if code_m:
            code = code_m.group(1)
            name = re.sub(r"\s*\([A-Z]{1,6}\).*$", "", raw).strip()
            name = clean(name)
        else:
            code = href.rstrip("/").split("/")[-1].upper()
            name = raw

        subjects.append((name, code, full_url))

    return subjects


def scrape_subject(subject_name: str, subject_code: str,
                   subject_url: str) -> list[dict]:
    """
    UNH courseblock structure:
      <div class="courseblock">
        <h2><strong>ACC 501 - Survey of Accounting </strong></h2>
        <p><strong>Credits:</strong> 4</p>
        <p><strong>Prerequisite(s):</strong> ACC 411...</p>
        [description is raw text between h2 and first <p>, not in a <p> tag]
      </div>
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
    content = soup.select_one("div.page_content") or soup.find("main") or soup.body
    course_blocks = content.select("div.courseblock") if content else []

    seen_codes: set[str] = set()
    courses: list[dict] = []

    for block in course_blocks:
        h2 = block.find("h2")
        if not h2:
            continue

        title_text = clean(h2.get_text())
        m = re.match(r"^([A-Z]{1,6}\s+\d{3,4}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
        if not m:
            continue

        code = clean(m.group(1))
        name = clean(m.group(2)).rstrip()

        if not CODE_RE.match(code):
            continue
        if code in seen_codes:
            continue
        seen_codes.add(code)

        # Extract prereqs from labeled <p> tags
        prereqs = ""
        for p in block.find_all("p"):
            strong = p.find("strong")
            if not strong:
                continue
            label = clean(strong.get_text()).rstrip(":")
            value = clean(p.get_text(" ").replace(strong.get_text(), "", 1))
            if re.match(r"Prerequisite[s]?", label, re.IGNORECASE):
                prereqs = extract_prereqs(value)
            elif re.match(r"Corequisite[s]?", label, re.IGNORECASE):
                if not prereqs:
                    prereqs = extract_prereqs(value)

        # Extract description from full block text (not in <p> tags)
        full = clean(block.get_text(" "))
        title_part = clean(h2.get_text())
        if title_part in full:
            full = full[full.index(title_part) + len(title_part):]
        full = clean(full)
        # Strip leading "Credits: N or N"
        full = re.sub(r"^Credits?:\s*[\d\s\-\u2013or]+\s*", "", full, flags=re.IGNORECASE).strip()
        # Stop at first metadata label
        for stop in [
            "Prerequisite(s):", "Prerequisite:", "Prerequisites:",
            "Corequisite(s):", "Corequisite:", "Equivalent(s):",
            "Grade Mode:", "Repeat Rule:", "Typically offered",
            "Mutual Exclusion:", "Same as:", "Note:", "Attribute:",
            "View Course Learning Outcomes",
        ]:
            if stop in full:
                full = full[:full.index(stop)]
        full = re.sub(r"View Course Learning Outcomes\s*", "", full, flags=re.IGNORECASE)
        full = clean(full)
        description = full if len(full) > 10 else ""

        # Per-course URL anchor
        slug = code.replace(" ", "")
        course_url = f"{subject_url}#{slug}"

        courses.append({
            "code":          code,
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
    print("Fetching subject index...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects — testing first 3\n")

    for subj_name, subj_code, url in subjects[:3]:
        print(f"Subject: {subj_name} ({subj_code})")
        print(f"URL:     {url}")
        try:
            courses = scrape_subject(subj_name, subj_code, url)
            print(f"Courses: {len(courses)}")
            for c in courses[:3]:
                print(
                    f"  {c['code']:12s} | {c['name'][:40]:40s} | "
                    f"prereqs: {c['prerequisites'][:40] or '-'}"
                )
                print(f"  {'':12s}   url: {c['url']}")
        except Exception as exc:
            print(f"  ERROR: {exc}")
        print()
        time.sleep(0.6)


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Fetching subject index...")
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

    for i, (subj_name, subj_code, subj_url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {subj_name} ({subj_code})...", end=" ", flush=True)
        try:
            courses = scrape_subject(subj_name, subj_code, subj_url)

            if not courses:
                print("0 courses, skipping")
                time.sleep(0.4)
                continue

            # Program = full subject name e.g. "Accounting"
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