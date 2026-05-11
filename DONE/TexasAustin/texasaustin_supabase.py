"""
University of Texas at Austin — Scrape → Supabase
Catalog: https://catalog.utexas.edu/general-information/coursesatoz/
Pattern: mirrors TAMU supabase script — scrape and upsert in one pass.

Program URL: the subject page itself, e.g.
  https://catalog.utexas.edu/general-information/coursesatoz/acc/

Run:
    pip install requests beautifulsoup4 supabase python-dotenv
    python utaustin_supabase.py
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

BASE      = "https://catalog.utexas.edu"
INDEX_URL = f"{BASE}/general-information/coursesatoz/"

SCHOOL_NAME        = "University of Texas at Austin"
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
    # Remove zero-width spaces and normalize whitespace
    text = text.replace("\u200b", "").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes_from_tag(p_tag, current_code=""):
    """
    Extract prereq codes from bubblelink hrefs after the Prerequisite: split.
    href="/search/?P=ACC%20311" -> "ACC 311"
    """
    seen = set()
    result = []

    def add(code):
        code = clean(code)
        if code and code != current_code and code not in seen:
            seen.add(code)
            result.append(code)

    for a in p_tag.find_all("a", class_="bubblelink"):
        href = a.get("href", "")
        m = re.search(r"[?&]P=([^&]+)", href)
        if m:
            add(unquote(m.group(1)))

    # Fallback: regex on plain text if no anchors found
    if not result:
        text = p_tag.get_text(" ")
        codes = re.findall(r"\b([A-Z][A-Z0-9]*(?: [A-Z][A-Z0-9]*)?\s+\d{3,4}[A-Z]?)\b", text)
        for c in codes:
            add(c)

    return ", ".join(result)


# ── Scraping ──────────────────────────────────────────────────────────────────

def get_subject_urls():
    """
    Returns [(dept_code, dept_name, url), ...] from the A-Z index.
    e.g. ("ACC", "Accounting", "https://catalog.utexas.edu/.../acc/")
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.find_all("a", href=re.compile(r"/general-information/coursesatoz/[^/]+/$")):
        href = a["href"]
        if href.rstrip("/").endswith("coursesatoz"):
            continue
        full_url = BASE + href if href.startswith("/") else href
        label = clean(a.get_text())
        m = re.match(r"^([A-Z][A-Z0-9 ]+?)\s+-\s+(.+)$", label)
        if m:
            dept_code = clean(m.group(1))
            dept_name = clean(m.group(2))
        else:
            dept_code = ""
            dept_name = label

        if full_url not in seen:
            seen.add(full_url)
            subjects.append((dept_code, dept_name, full_url))

    return subjects


def scrape_subject(dept_code, dept_name, url):
    """
    Fetch a subject page and return list of course dicts.
    UT Austin: h5 tags for titles, p siblings for description/prereqs.
    """
    try:
        resp = SESSION.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    content = soup.find("div", class_="page_content") or soup.find("body")
    if not content:
        return []

    h5_tags = content.find_all("h5")
    if not h5_tags:
        print(f"  No courses found at {url}")
        return []

    courses = []

    for h5 in h5_tags:
        title_text = clean(h5.get_text(" ", strip=True))

        # Strip TCCN annotation: "(TCCN: ACCT 2301)"
        title_text = re.sub(r"\s*\(TCCN:[^)]+\)", "", title_text).strip()

        # Parse: "ACC 311. Fundamentals of Financial Accounting."
        m = re.match(r"^([A-Z][A-Z0-9 ]*?\s+\d{3,4}[A-Z]?H?)\.\s+(.+?)\.?\s*$", title_text)
        if m:
            course_code = clean(m.group(1))
            course_name = clean(m.group(2))
        else:
            parts = title_text.split(".", 1)
            course_code = clean(parts[0])
            course_name = clean(parts[1]).strip(".") if len(parts) > 1 else ""

        if not course_code:
            continue

        # Collect p siblings until next h5
        desc_parts  = []
        prereq_codes = ""

        for sib in h5.next_siblings:
            if getattr(sib, "name", None) == "h5":
                break
            if getattr(sib, "name", None) != "p":
                continue
            p_text = clean(sib.get_text(" ", strip=True))
            if not p_text:
                continue

            prereq_split = re.split(
                r"[Pp]rerequisite[s]?(?:\s*/\s*[Cc]orequisite[s]?)?\s*:",
                p_text, maxsplit=1
            )
            if len(prereq_split) > 1:
                before = clean(prereq_split[0])
                if before:
                    desc_parts.append(before)
                # Extract codes from anchors after the Prerequisite: split point
                full_html  = str(sib)
                split_idx  = re.search(
                    r"[Pp]rerequisite[s]?(?:\s*/\s*[Cc]orequisite[s]?)?\s*:",
                    full_html
                )
                if split_idx:
                    prereq_html = full_html[split_idx.end():]
                    dummy = BeautifulSoup(f"<p>{prereq_html}</p>", "html.parser").find("p")
                    prereq_codes = extract_prereq_codes_from_tag(dummy, current_code=course_code)
            else:
                desc_parts.append(p_text)

        description = clean(" ".join(desc_parts))

        courses.append({
            "code":         course_code,
            "name":         course_name,
            "description":  description,
            "prerequisites": prereq_codes,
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
    print("Step 1: Collecting subject URLs from A-Z index...")
    subjects = get_subject_urls()
    print(f"  Found {len(subjects)} subjects\n")

    school_id = upsert_school(SCHOOL_NAME, SCHOOL_TYPE, SCHOOL_CATALOG_URL)
    print(f"School id: {school_id}\n")

    program_cache = {}  # dept_name -> program_id
    total  = 0
    errors = 0

    for i, (dept_code, dept_name, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] {dept_code} - {dept_name}")

        try:
            courses = scrape_subject(dept_code, dept_name, url)
        except Exception as e:
            print(f"  ERROR scraping {url}: {e}")
            errors += 1
            time.sleep(2)
            continue

        if not courses:
            print(f"  → 0 courses, skipping")
            continue

        # Upsert program (url = the subject page itself)
        if dept_name not in program_cache:
            try:
                pid = upsert_program(school_id, dept_name, url=url)
                program_cache[dept_name] = pid
                print(f"  Program upserted: '{dept_name}' (id={pid}, url={url})")
            except Exception as e:
                print(f"  ERROR upserting program '{dept_name}': {e}")
                errors += 1
                continue

        program_id = program_cache[dept_name]

        # Upsert courses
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