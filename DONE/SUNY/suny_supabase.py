"""
Stony Brook University — Course Catalog → Supabase
Catalog: https://catalog.stonybrook.edu/content.php?catoid=11&navoid=1135
System:  Acalog (Modern Campus Catalog) — plain requests, no JS

Schema (matches existing project DB):
  schools:  id, name, type, catalog_url
  programs: id, school_id, name, credential, url
  courses:  id, program_id, code, name, description, prerequisites, url

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python3 stonybrook_supabase.py test   ← first 30 courses, no DB writes
    python3 stonybrook_supabase.py        ← full run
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

BASE        = "https://catalog.stonybrook.edu"
CATOID      = "11"
NAVOID      = "1135"
LIST_URL    = f"{BASE}/content.php"
COURSE_URL  = f"{BASE}/preview_course_nopop.php"
SCHOOL_NAME = "Stony Brook University"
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
    for stop in ["Offered:", "Offered as", "SBC:", "DEC:", "Advisory Preq",
                 "Not for credit", "This course is offered"]:
        if stop in text:
            text = text[:text.index(stop)]
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── pagination ────────────────────────────────────────────────────────────────

def get_all_course_ids() -> list[tuple[str, str]]:
    """Paginate Acalog course list, return [(title, coid), ...]."""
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
    """Fetch and parse one SBU course detail page."""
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

    title_el = (
        soup.find("h1", {"id": "course_preview_title"})
        or soup.find("h1")
        or soup.find("h2")
    )
    if not title_el:
        return None

    title_text = clean(title_el.get_text())
    m = re.match(r"^([A-Z]{2,5}\s+\d{3}[A-Z]?)\s*[-–]\s*(.+)$", title_text)
    if not m:
        return None

    code    = clean(m.group(1))
    name    = clean(m.group(2))
    subject = code.split()[0] if code.split() else ""

    content = (
        soup.find("div", {"class": "block_content"})
        or soup.find("td",  {"class": "block_content"})
        or soup.find("div", {"id": "course_preview_content"})
    )
    if not content:
        return {"code": code, "name": name, "subject": subject,
                "description": "", "prerequisites": "",
                "url": f"{COURSE_URL}?catoid={CATOID}&coid={coid}"}

    paragraphs = [clean(p.get_text(" ")) for p in content.find_all("p") if clean(p.get_text())]

    description = ""
    prereqs     = ""

    for para in paragraphs:
        if re.match(r"^\d+\s+credits?\.?$", para, re.IGNORECASE):
            continue

        prereq_match = re.match(
            r"^(?:Prerequisite[s]?(?:/Corequisite[s]?)?|Corequisite[s]?)\s*[:(]\s*(.+)",
            para, re.IGNORECASE,
        )
        if prereq_match:
            prereqs = extract_prereqs(prereq_match.group(1))
            continue

        if re.match(r"^(?:Advisory|Recommended|Note)[\s:]", para, re.IGNORECASE):
            continue

        if not description and len(para) > 20:
            desc = para

            # Strip leading "CODE NNN - Name " prefix using known values
            code_esc = re.escape(code)
            name_esc = re.escape(name)
            prefix_re = re.compile(
                rf"^{code_esc}[A-Za-z]?\s*[-–]\s*{name_esc}\s+",
                re.IGNORECASE,
            )
            desc = prefix_re.sub("", desc).strip()

            # Split off inline prereqs
            for label in ["Prerequisite(s):", "Prerequisites:", "Prerequisite:",
                          "Corequisite(s):", "Corequisites:", "Corequisite:"]:
                if label in desc and not prereqs:
                    parts = desc.split(label, 1)
                    desc = parts[0]
                    req_raw = parts[1]
                    for stop in ["Offered:", "SBC:", "DEC:", "Advisory", "Not for credit"]:
                        if stop in req_raw:
                            req_raw = req_raw[:req_raw.index(stop)]
                    prereqs = extract_prereqs(req_raw)
                    break

            # Strip trailing metadata — loop to handle stacked tags
            for _ in range(3):
                prev = desc
                desc = re.sub(r"\s*\(?\d+-?\d*\s+credits?\)?\.?,?\s*$", "", desc, flags=re.IGNORECASE).strip()
                desc = re.sub(r"\s*(?:SBC|DEC):[\w,\s+]+$", "", desc).strip()
                desc = re.sub(r"\s*(?:Offered|This course is offered as).*$", "", desc, flags=re.IGNORECASE).strip()
                desc = re.sub(r"\s*Advisory Preq:.*$", "", desc, flags=re.IGNORECASE).strip()
                desc = re.sub(r"\s*Repeatable:.*$", "", desc, flags=re.IGNORECASE).strip()
                if desc == prev:
                    break

            description = desc

    return {
        "code":          code,
        "name":          name,
        "subject":       subject,
        "description":   description,
        "prerequisites": prereqs,
        "url":           f"{COURSE_URL}?catoid={CATOID}&coid={coid}",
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
    print("Paginating course list…")
    all_ids = get_all_course_ids()

    seen_coids: set[str] = set()
    unique_ids = []
    for title, coid in all_ids:
        if coid not in seen_coids:
            seen_coids.add(coid)
            unique_ids.append((title, coid))

    print(f"Found {len(unique_ids)} unique courses — testing first 30\n")

    for title, coid in unique_ids[:30]:
        print(f"  {title[:50]}…", end=" ", flush=True)
        course = fetch_course(coid)
        if course:
            print(
                f"{course['code']:12s} | {course['name'][:35]:35s} | "
                f"prereqs: {course['prerequisites'][:40] or '—'}"
            )
            print(f"  {'':12s}   url: {course['url']}")
        else:
            print("skipped")
        time.sleep(0.4)


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Paginating course list…")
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
        print(f"[{i:4d}/{len(unique_ids)}] {title[:45]}…", end=" ", flush=True)
        try:
            course = fetch_course(coid)
            if not course:
                print("skipped")
                time.sleep(0.3)
                continue

            subject = course["subject"]

            # Program = subject code prefix (e.g. "CSE", "MTH", "PHY")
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
            print(f"✓  prereqs: {course['prerequisites'][:40] or '—'}")
            time.sleep(0.4)

        except Exception as exc:
            print(f"ERROR — {exc}")
            time.sleep(2)

    print(f"\n✅  Done! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()