"""
University of Tennessee, Knoxville — Scrape → Supabase
Catalog: https://catalog.utk.edu (Acalog, catoid=56)
Pattern: mirrors TAMU supabase script — scrape and upsert in one pass.

Program URL: Acalog course-list page filtered by subject prefix keyword
  e.g. https://catalog.utk.edu/content.php?catoid=56&navoid=12117
       &filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[keyword]=ACCT

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python utk_supabase.py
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

BASE     = "https://catalog.utk.edu"
CATOID   = "56"
NAVOID   = "12117"   # Course Descriptions navoid for 2026-2027 catalog
LIST_URL = (
    f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"
    f"&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]="
)

SCHOOL_NAME        = "University of Tennessee, Knoxville"
SCHOOL_TYPE        = "Public University"
SCHOOL_CATALOG_URL = f"{BASE}/index.php?catoid={CATOID}"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def program_url_for_prefix(prefix):
    """Return a stable Acalog URL filtered to this dept's subject prefix."""
    return (
        f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"
        f"&filter[item_type]=3&filter[only_active]=1&filter[3]=1"
        f"&filter[keyword]={prefix}"
    )


def derive_prefix(code):
    """Extract subject prefix from course code, e.g. 'ACCT 311' -> 'ACCT'."""
    m = re.match(r"^([A-Z]{2,6})", code.strip())
    return m.group(1) if m else ""


# ── Acalog scraping ───────────────────────────────────────────────────────────

def get_course_links(max_pages=999):
    """
    Paginate the Acalog course list and return:
      [(dept_name, course_code, course_name, coid), ...]
    """
    links = []
    page  = 1
    utk_dept_pattern = re.compile(r"^\(([A-Z]+)\)\s+(.+)$")
    current_dept = ""

    while True:
        url  = LIST_URL + str(page)
        resp = SESSION.get(url, timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        for td in soup.find_all("td"):
            anchors = td.find_all("a", href=re.compile(r"preview_course_nopop"))
            text    = clean(td.get_text())

            if not anchors:
                dm = utk_dept_pattern.match(text)
                if dm:
                    current_dept = clean(dm.group(2))
                continue

            if len(anchors) == 1:
                a = anchors[0]
                coid_m = re.search(r"coid=(\d+)", a["href"])
                if not coid_m:
                    continue
                coid  = coid_m.group(1)
                title = clean(a.get_text())
                m = re.match(r"^([A-Z]{2,6}\s+\d{3,4}[A-Z]?\*?)\s+-\s+(.*)", title)
                code  = clean(m.group(1)) if m else title
                name  = clean(m.group(2)) if m else ""
                links.append((current_dept, code, name, coid))

        next_btn = soup.find("a", string=re.compile(r"Next|Forward"))
        if not next_btn or page >= max_pages:
            break
        page += 1
        print(f"  Page {page}, {len(links)} links so far...")
        time.sleep(0.5)

    return links


def get_course_detail(coid):
    """Fetch Acalog detail page and return (description, prereqs)."""
    url  = f"{BASE}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    content = soup.find("td", class_="block_content")
    if not content:
        return "", ""

    h1 = None
    for tag in content.find_all("h1"):
        if re.search(r"[A-Z]{2,6}\s+\d{3,4}", tag.get_text()):
            h1 = tag
            break
    if not h1:
        return "", ""

    text = ""
    for sib in h1.next_siblings:
        text += sib.get_text(" ") if hasattr(sib, "get_text") else str(sib)
    text = clean(text)

    for stop in ["Back to Top", "Print-Friendly Page", "Facebook this Page"]:
        if stop in text:
            text = text.split(stop)[0]

    text = re.sub(r"^\.\s*", "", text)
    text = re.sub(r"^\d+\s+Credit Hours?\s*", "", text).strip()

    # UTK uses "(RE) Prerequisite(s):" and "(RE) Corequisite(s):"
    prereq_pattern = re.compile(
        r"(?:\(RE\)\s*)?(?:[Pp]rerequisite[s]?|[Cc]orequisite[s]?)"
        r"(?:\([sS]\))?(?:\s*/\s*(?:[Pp]rerequisite[s]?|[Cc]orequisite[s]?)(?:\([sS]\))?)?\s*:"
    )

    parts = prereq_pattern.split(text, maxsplit=1)
    prereqs     = ""
    description = ""

    if len(parts) > 1:
        before = clean(parts[0])
        after  = parts[1]
        prereq_sentence = re.split(r"\.\s+[A-Z]", after)[0]
        prereq_sentence = re.split(
            r"\b(Cross-listed|Note|Offered|Credit|Comment|Registration|Repeatability|Grading)",
            prereq_sentence
        )[0]
        prereqs     = extract_prereq_codes(prereq_sentence)
        remainder   = after[len(prereq_sentence):].lstrip(". ").strip()
        description = clean(before) if before else clean(remainder)
    else:
        description = text

    for stop in ["Cross-listed", "Offered only", "Credit not allowed", "Note:",
                 "Comment(s):", "Registration Restriction", "Repeatability:"]:
        if stop in description:
            description = description.split(stop)[0]
    description = clean(description)

    return description, prereqs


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
    print("Step 1: Collecting course links from Acalog...")
    links = get_course_links()
    print(f"  Found {len(links)} courses total\n")

    school_id = upsert_school(SCHOOL_NAME, SCHOOL_TYPE, SCHOOL_CATALOG_URL)
    print(f"School id: {school_id}\n")

    program_cache = {}  # dept_name -> program_id
    prefix_cache  = {}  # dept_name -> subject prefix
    total  = 0
    errors = 0

    for i, (dept_name, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  [{i}/{len(links)}] processing...")

        # Derive prefix from first course seen in this dept
        if dept_name not in prefix_cache:
            prefix_cache[dept_name] = derive_prefix(code)
        p_url = program_url_for_prefix(prefix_cache[dept_name])

        # Upsert program (cached)
        if dept_name not in program_cache:
            try:
                pid = upsert_program(school_id, dept_name, url=p_url)
                program_cache[dept_name] = pid
                print(f"  Program: {dept_name:45s} prefix={prefix_cache[dept_name]:8s} id={pid}")
            except Exception as e:
                print(f"  ERROR upserting program '{dept_name}': {e}")
                errors += 1
                continue

        program_id = program_cache[dept_name]

        # Fetch course detail page
        try:
            description, prereqs = get_course_detail(coid)
            time.sleep(0.4)
        except Exception as e:
            print(f"  ERROR fetching {code} (coid={coid}): {e}")
            errors += 1
            time.sleep(1)
            continue

        # Upsert course + program_course
        try:
            course_id = upsert_course(program_id, code, name, description, prereqs)
            upsert_program_course(program_id, course_id, position=i + 1)
            total += 1
        except Exception as e:
            print(f"  ERROR upserting course {code}: {e}")
            errors += 1

    print(f"\nDone! {total} courses upserted, {errors} errors.")
    print(f"Programs: {len(program_cache)}")


if __name__ == "__main__":
    main()