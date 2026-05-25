"""
University of Oklahoma — Course Catalog → Supabase
Catalog: https://ou-public.courseleaf.com/courses/
System:  Courseleaf (server-rendered, plain requests)

Schema (matches existing project DB):
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python ou_supabase.py
    python ou_supabase.py test   ← first 3 subjects only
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

BASE          = "https://ou-public.courseleaf.com"
INDEX_URL     = f"{BASE}/courses/"
SCHOOL_NAME   = "University of Oklahoma"
SCHOOL_TYPE   = "Public University"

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


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str, current_code: str = "") -> str:
    """Pull OU-style 4-digit course codes from a prereq string."""
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z][A-Z0-9 ]*\s+\d{4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── index page ────────────────────────────────────────────────────────────────

def get_subject_links() -> list[tuple[str, str]]:
    """
    Returns [(subject_name, full_url), ...]
    Link text format: "NAS-Native American Studies", "CL C-Classical Culture"
    URL format:       /courses/nas/   /courses/cl_c/
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if re.search(r"^/courses/[a-z0-9_]+/$", href):
            full_url = BASE + href
            if full_url in seen:
                continue
            seen.add(full_url)

            raw_name = clean(a.get_text())
            # "NAS-Native American Studies" → "Native American Studies"
            # "CL C-Classical Culture"      → "Classical Culture"
            name = re.sub(r"^[A-Z][A-Z0-9 _]*-", "", raw_name).strip()
            if not name:
                name = raw_name

            subjects.append((name, full_url))

    return subjects


# ── subject page ──────────────────────────────────────────────────────────────

def scrape_subject(subject_name: str, subject_url: str) -> list[dict]:
    """
    Scrape one Courseleaf subject page.
    Returns list of course dicts ready for Supabase insert.
    """
    for attempt in range(3):
        try:
            resp = SESSION.get(subject_url, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                raise
            wait = (attempt + 1) * 3
            print(f"  Retrying in {wait}s… ({exc})")
            time.sleep(wait)

    soup = BeautifulSoup(resp.text, "html.parser")
    courses: list[dict] = []

    for block in soup.select("div.courseblock"):
        # ── title ─────────────────────────────────────────────────────────────
        title_el = block.select_one("p.courseblocktitle, h2.courseblocktitle, .cb_title")
        if not title_el:
            continue

        strong = title_el.select_one("strong")
        title_text = clean((strong or title_el).get_text(" "))

        # Remove cross-listing slash variant: "CS 2334/CS 2334H …"
        title_text = re.sub(r"/[A-Z]{1,6}(?:\s+[A-Z]{1,6})*\s+\d{4}[A-Z]?", "", title_text)

        # "NAS 1013. Introduction to Native American Studies. 3 Credit Hours."
        m = re.match(
            r"^([A-Z][A-Z0-9 ]*\s+\d{4}[A-Z]?)\.\s+(.+?)\.\s+[\d\-–]+ Credit Hours?",
            title_text,
            re.IGNORECASE,
        )
        if not m:
            parts = title_text.split(".", 1)
            if len(parts) < 2:
                continue
            code = clean(parts[0])
            name = clean(parts[1])
            name = re.sub(r"\.\s*[\d\-–]+ Credit Hours?\.?$", "", name, flags=re.IGNORECASE).strip()
        else:
            code = clean(m.group(1))
            name = clean(m.group(2))

        # Strip trailing period from name (e.g. "The Understanding of Art.")
        name = re.sub(r"\.\s*$", "", name).strip()

        if not code or not name:
            continue

        # ── description + prereqs ─────────────────────────────────────────────
        desc_el = block.select_one("p.courseblockdesc, .cb_desc")
        full_desc = clean(desc_el.get_text(" ")) if desc_el else ""

        description = full_desc
        prereqs = ""

        for label in [
            "Prerequisite:", "Prerequisites:",
            "Prerequisite/Corequisite:", "Prerequisites/Corequisites:",
            "Corequisite:", "Corequisites:",
        ]:
            if label in full_desc:
                before, _, after = full_desc.partition(label)
                description = clean(before)
                prereq_raw = after.split(".")[0]
                prereq_raw = re.split(
                    r"\b(Cross[- ]?[Ll]ist|Note:|Credit will not|May not)", prereq_raw
                )[0]
                prereqs = extract_prereqs(prereq_raw, current_code=code)
                break

        # Strip trailing metadata (semester tags, gen-ed tags, stray periods) —
        # loop because tags can appear in either order: "(F, Sp) [IV-AF] ."
        for _ in range(4):
            prev = description
            description = re.sub(r"\s*\[[\w\s\-]+\]\s*\.?\s*$", "", description).strip()
            description = re.sub(
                r"\s*\(\s*(?:F|Sp|Su|Alt\.?\s*(?:F|Sp|Su)?|Irreg\.?)"
                r"(?:[,\s]*(?:F|Sp|Su|Alt\.?\s*(?:F|Sp|Su)?|Irreg\.?))*\s*\)\s*\.?\s*$",
                "",
                description,
            ).strip()
            description = re.sub(r"\s*\.\s*$", "", description).strip()
            if description == prev:
                break

        # Crosslisting-only descriptions → blank
        description = re.sub(
            r"^\s*\(?Cross(?:listed|[- ]?[Ll]ist(?:ed|ing)?)\s+with[^)]*\)?\s*\.?\s*$",
            "",
            description,
            flags=re.IGNORECASE,
        ).strip()

        # Build a per-course URL using the subject slug + anchor
        # e.g. https://ou-public.courseleaf.com/courses/nas/#NAS1013
        slug_code = code.replace(" ", "")          # "NAS 1013" → "NAS1013"
        course_url = f"{subject_url}#{slug_code}"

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
                    f"  {c['code']:20s} | {c['name'][:45]:45s} | "
                    f"prereqs: {c['prerequisites'] or '—'}"
                )
                print(f"  {'':20s}   url: {c['url']}")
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

            # Program URL = the subject index page itself
            if subj_name not in program_cache:
                program_cache[subj_name] = upsert_program(
                    school_id=school_id,
                    name=subj_name,
                    url=subj_url,          # ← full subject page URL stored on program
                )
            program_id = program_cache[subj_name]

            for course in courses:
                upsert_course(
                    program_id=program_id,
                    code=course["code"],
                    name=course["name"],
                    description=course["description"],
                    prerequisites=course["prerequisites"],
                    url=course["url"],     # ← per-course anchor URL
                )

            total_courses += len(courses)
            print(f"{len(courses)} courses upserted")
            time.sleep(0.5)

        except Exception as exc:
            print(f"ERROR — {exc}")
            time.sleep(2)

    print(f"\n✅  Done! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()