"""
University of Oregon — Scraper → Supabase (single pass)
Catalog: https://catalog.uoregon.edu/courses/
System:  Courseleaf (JS-rendered — requires Playwright)

Setup (run once):
    pip install playwright beautifulsoup4 supabase python-dotenv
    playwright install chromium

.env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_KEY=your-service-role-key

Run:
    python3 uoregon_supabase.py          # full scrape + upload
    python3 uoregon_supabase.py --test   # test 2 depts, no DB writes
"""

import asyncio
import re
import sys
import os
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE        = "https://catalog.uoregon.edu"
INDEX_URL   = f"{BASE}/courses/"
SCHOOL_NAME = "University of Oregon"
SCHOOL_TYPE = "Public University"


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = (text.replace("\u00a0", " ").replace("\u200b", "")
                .replace("\u2019", "'").replace("\u2018", "'")
                .replace("\u201c", '"').replace("\u201d", '"')
                .replace("\u2013", "-").replace("\u2014", "-"))
    return re.sub(r"\s+", " ", text).strip()


def fix_case(name):
    name = name.title()
    name = re.sub(
        r'\b(I{1,3}|Iv|Vi{0,3}|Ix|Cs|It|Ai|Sql|Api|Html|Css|Ui|Ux|Us|Ii|Iii|Iv|Vi|Vii|Viii)\b',
        lambda m: m.group(0).upper(), name
    )
    return name


def extract_prereq_codes(text):
    codes = re.findall(r'\b([A-Z]{1,6}\s+\d+[A-Z0-9]*)\b', text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── Page parser ───────────────────────────────────────────────────────────────

TITLE_RE = re.compile(
    r'^([A-Z][A-Z0-9]+\s+\d+[A-Z0-9]*)[.\s]+(.+?)\.\s+[\d\-\.]+\+?\s*Credits?\.\s*$',
    re.IGNORECASE
)

REQUISITE_RE = re.compile(
    r'Requisites?:\s*(?:Pre-?\s*or\s*coreq(?:uisites?)?:|Prereq(?:uisites?)?:)?\s*(.+)',
    re.IGNORECASE
)


def parse_page(html, dept_name):
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    for block in soup.find_all("div", class_="courseblock"):
        title_tag = block.find("p", class_="courseblocktitle")
        if not title_tag:
            continue
        raw = clean(title_tag.get_text()).strip("*+^").strip()
        m = TITLE_RE.match(raw)
        if not m:
            continue

        course_code = clean(m.group(1))
        course_name = fix_case(clean(m.group(2)).strip("*+^").strip())

        desc_tag    = block.find("p", class_="courseblockdesc")
        desc_text   = clean(desc_tag.get_text()) if desc_tag else ""
        extra_texts = [clean(p.get_text()) for p in block.find_all("p", class_="courseblockextra")]

        # Prerequisites — UO uses "Requisites:" label
        prerequisites = ""
        for extra in extra_texts:
            rm = REQUISITE_RE.search(extra)
            if rm:
                prereq_raw = rm.group(1).split(".")[0]
                prerequisites = extract_prereq_codes(prereq_raw)
                break
        if not prerequisites:
            rm = REQUISITE_RE.search(desc_text)
            if rm:
                prereq_raw = rm.group(1).split(".")[0]
                prerequisites = extract_prereq_codes(prereq_raw)

        # Description — strip Requisites, Additional Information, Repeatable
        description = re.split(r'Requisites?:', desc_text, flags=re.IGNORECASE)[0]
        description = re.split(r'Additional Information:', description, flags=re.IGNORECASE)[0]
        description = re.sub(r'\.?\s*Repeatable\s+\d+\s+times.*$', '', description, flags=re.IGNORECASE)
        description = clean(description)

        courses.append({
            "code":          course_code,
            "name":          course_name,
            "description":   description,
            "prerequisites": prerequisites,
            "url":           f"{BASE}/courses/crs-{course_code.split()[0].lower()}/",
        })

    return courses


# ── Playwright ────────────────────────────────────────────────────────────────

async def load(page, url):
    await page.goto(url, wait_until="networkidle", timeout=30000)
    await asyncio.sleep(1.5)
    return await page.content()


async def get_subjects(page):
    html = await load(page, INDEX_URL)
    soup = BeautifulSoup(html, "html.parser")
    subjects = []
    seen = set()
    for a in soup.find_all("a", href=re.compile(r"/courses/crs-[^/]+/?$")):
        href = a["href"]
        txt  = clean(a.get_text())
        m    = re.match(r'^(.+?)\s*\(([^)]+)\)\s*$', txt)
        dept_name = clean(m.group(1)) if m else txt
        url = (BASE + href if href.startswith("/") else href).rstrip("/") + "/"
        if url not in seen:
            seen.add(url)
            subjects.append((dept_name, url))
    return subjects


# ── Supabase helpers (select-first pattern) ───────────────────────────────────

def upsert_school():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": SCHOOL_NAME, "type": SCHOOL_TYPE, "catalog_url": INDEX_URL}
    ).execute()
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
    supabase.table("courses").insert(
        {
            "program_id":    program_id,
            "code":          course["code"],
            "name":          course["name"],
            "description":   course["description"],
            "prerequisites": course["prerequisites"],
            "url":           course["url"],
        }
    ).execute()


# ── Test mode (no DB writes) ──────────────────────────────────────────────────

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg = await browser.new_page()

        print("Fetching subject list...")
        subjects = await get_subjects(pg)
        print(f"Found {len(subjects)} subjects — testing first 2\n")

        for dept_name, url in subjects[:2]:
            print(f"Subject: {dept_name}  ({url})")
            html   = await load(pg, url)
            courses = parse_page(html, dept_name)
            print(f"  {len(courses)} courses parsed")
            for r in courses[:4]:
                print(f"  {r['code']:12s} | {r['name'][:40]:40s}")
                print(f"               desc:    {r['description'][:80]}")
                print(f"               prereqs: {r['prerequisites'] or '-'}")
            print()

        await browser.close()


# ── Main (scrape + upload) ────────────────────────────────────────────────────

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        pg = await browser.new_page()

        print("Fetching subject list...")
        subjects = await get_subjects(pg)
        print(f"Found {len(subjects)} subjects\n")

        print("Upserting school...")
        school_id = upsert_school()
        print(f"  school_id = {school_id}\n")

        program_cache = {}
        total_courses = 0

        for i, (dept_name, url) in enumerate(subjects, 1):
            print(f"[{i:3d}/{len(subjects)}] {dept_name}...", end=" ", flush=True)
            try:
                html    = await load(pg, url)
                courses = parse_page(html, dept_name)

                if not courses:
                    print("0 courses, skipping")
                    continue

                if dept_name not in program_cache:
                    program_cache[dept_name] = upsert_program(school_id, dept_name, url)
                program_id = program_cache[dept_name]

                for course in courses:
                    upsert_course(program_id, course)
                    total_courses += 1

                print(f"{len(courses)} courses upserted")

            except Exception as e:
                print(f"ERROR — {e}")
                await asyncio.sleep(2)

        await browser.close()
        print(f"\nDone! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        asyncio.run(test())
    else:
        asyncio.run(main())