"""
University of Nevada, Reno — Course Catalog → Supabase
Catalog: https://catalog.unr.edu/
System:  Acalog (Modern Campus Catalog) — plain requests, no JS

Schema:
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    python3 unr_supabase.py test   ← first 30 courses, no DB writes
    python3 unr_supabase.py        ← full run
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

BASE        = "https://catalog.unr.edu"
CATOID      = "58"
NAVOID      = "120326"
LIST_URL    = f"{BASE}/content.php"
COURSE_URL  = f"{BASE}/preview_course_nopop.php"
SCHOOL_NAME = "University of Nevada, Reno"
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


# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    if not text:
        return ""
    for stop in ["ACT ", "SAT ", "GPA ", "grade of", "permission",
                 "instructor", "advisor", "department"]:
        if stop.lower() in text.lower():
            idx = text.lower().index(stop.lower())
            text = text[:idx]
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3,4}[A-Z]{0,2})\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── pagination ────────────────────────────────────────────────────────────────

def get_all_course_ids() -> list[tuple[str, str]]:
    courses: list[tuple[str, str]] = []
    page = 1
    while True:
        params = {
            "catoid":              CATOID,
            "navoid":              NAVOID,
            "filter[item_type]":   "3",
            "filter[only_active]": "1",
            "filter[3]":           "1",
            "filter[cpage]":       str(page),
            "expand":              "1",
        }
        resp = SESSION.get(LIST_URL, params=params, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        found = 0
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            m = re.search(r"preview_course_nopop\.php\?catoid=\d+&coid=(\d+)", href)
            if m:
                coid  = m.group(1)
                title = clean(a.get_text())
                if title and coid:
                    courses.append((title, coid))
                    found += 1

        print(f"  Page {page}: {found} courses", flush=True)
        if found == 0:
            break
        page += 1
        time.sleep(0.4)

    return courses


# ── course detail ─────────────────────────────────────────────────────────────

def fetch_course(coid: str) -> dict | None:
    params = {"catoid": CATOID, "coid": coid}
    for attempt in range(3):
        try:
            resp = SESSION.get(COURSE_URL, params=params, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                return None
            time.sleep((attempt + 1) * 3)

    soup = BeautifulSoup(resp.text, "html.parser")

    title_el = soup.find("h1", {"id": "course_preview_title"}) or soup.find("h1")
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    m = re.match(r"^([A-Z]{2,5}\s+\d{3,4}[A-Z]{0,2})\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code    = clean(m.group(1))
    name    = clean(m.group(2))
    subject = code.split()[0] if code.split() else ""

    # Extract content from after the <hr> following h1
    hr = title_el.find_next("hr") if title_el else None
    if hr:
        content_soup = BeautifulSoup("", "html.parser")
        for sib in hr.next_siblings:
            content_soup.append(BeautifulSoup(str(sib), "html.parser"))
        content_text = clean(content_soup.get_text(" "))
    else:
        full_text = soup.get_text(" ")
        idx = full_text.rfind(title_text)
        content_text = full_text[idx + len(title_text):] if idx != -1 else full_text

    for stop_marker in ["Back to Top", "Click here for course scheduling",
                        "Check course textbook", "Print-Friendly Page",
                        "Employment & Careers", "Non-Discrimination"]:
        if stop_marker in content_text:
            content_text = content_text[:content_text.index(stop_marker)]

    content_text = clean(content_text)
    raw_parts = [clean(s) for s in re.split(r"\s{3,}", content_text) if len(clean(s)) > 5]

    description = ""
    prereqs     = ""

    SKIP_RE = re.compile(
        r"^(?:Grading Basis|Units of|Offered|Maximum units|Student Learning|"
        r"Upon completion|Click here|Check course|Lecture|Lab|Credits?:|"
        r"\d+\s+units?|Student Learning Outcomes|\d+\.|CO\d)",
        re.IGNORECASE,
    )

    for part in raw_parts:
        req_m = re.match(
            r"^(?:Prerequisite[s]?(?:/Corequisite[s]?)?|Corequisite[s]?)\s*[:(]\s*(.+)",
            part, re.IGNORECASE,
        )
        if req_m:
            prereqs = extract_prereqs(req_m.group(1))
            continue

        if SKIP_RE.match(part):
            continue

        if code in part and (name[:15] in part) and len(part) < 200:
            stripped = re.sub(
                rf"{re.escape(code)}[^-]*[-–]\s*{re.escape(name)}\s*\([^)]*\)[^.]*\.",
                "", part
            ).strip()
            if stripped and len(stripped) > 20 and not description:
                description = stripped
            continue

        if not description and len(part) > 30:
            description = part

    if description and not prereqs:
        for label in ["Prerequisite(s):", "Prerequisites:", "Prerequisite:",
                      "Corequisite(s):", "Corequisites:"]:
            if label in description:
                parts = description.split(label, 1)
                description = clean(parts[0])
                prereqs = extract_prereqs(parts[1])
                break

    for pattern in [
        r"\s*Grading Basis:.*$",
        r"\s*Units of.*$",
        r"\s*Offered:.*$",
        r"\s*Maximum units.*$",
        r"\s*Per University policy.*$",
    ]:
        description = re.sub(pattern, "", description, flags=re.IGNORECASE).strip()

    if description and re.match(r"^Per University policy", description, re.IGNORECASE):
        description = ""

    course_url = f"{COURSE_URL}?catoid={CATOID}&coid={coid}"

    return {
        "code":          code,
        "name":          name,
        "subject":       subject,
        "description":   description,
        "prerequisites": prereqs,
        "url":           course_url,
    }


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
    print("Paginating course list...")
    all_ids = get_all_course_ids()

    seen_coids: set[str] = set()
    unique_ids = []
    for title, coid in all_ids:
        if coid not in seen_coids:
            seen_coids.add(coid)
            unique_ids.append((title, coid))

    print(f"Found {len(unique_ids)} unique courses — testing first 30\n")

    for title, coid in unique_ids[:30]:
        print(f"  {title[:50]}...", end=" ", flush=True)
        course = fetch_course(coid)
        if course:
            print(
                f"{course['code']:12s} | {course['name'][:35]:35s} | "
                f"prereqs: {course['prerequisites'][:40] or '-'}"
            )
            print(f"  {'':12s}   url: {course['url']}")
        else:
            print("skipped")
        time.sleep(0.4)


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Paginating course list...")
    all_ids = get_all_course_ids()

    seen_coids: set[str] = set()
    unique_ids = []
    for title, coid in all_ids:
        if coid not in seen_coids:
            seen_coids.add(coid)
            unique_ids.append((title, coid))

    print(f"Found {len(unique_ids)} unique courses\n")

    school_id = upsert_school(
        name=SCHOOL_NAME,
        school_type=SCHOOL_TYPE,
        catalog_url=f"{LIST_URL}?catoid={CATOID}&navoid={NAVOID}",
    )
    print(f"School ID: {school_id}\n")

    program_cache: dict[str, str] = {}
    total_courses = 0

    for i, (title, coid) in enumerate(unique_ids, 1):
        print(f"[{i:4d}/{len(unique_ids)}] {title[:45]}...", end=" ", flush=True)
        try:
            course = fetch_course(coid)
            if not course:
                print("skipped")
                time.sleep(0.3)
                continue

            subject = course["subject"]

            if subject not in program_cache:
                prog_url = (
                    f"{LIST_URL}?catoid={CATOID}&navoid={NAVOID}"
                    f"&filter[item_type]=3&filter[only_active]=1"
                    f"&filter[prefix]={subject}"
                )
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
            print(f"ok  prereqs: {course['prerequisites'][:40] or '-'}")
            time.sleep(0.4)

        except Exception as exc:
            print(f"ERROR - {exc}")
            time.sleep(2)

    print(f"\nDone! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()