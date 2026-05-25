"""
Community College of Rhode Island — Course Scraper → CSV
Catalog: https://catalog.ccri.edu/course-descriptions/
System:  Coursedog/custom static catalog — JS-rendered or IP-blocked

Strategy:
  1. Playwright to load the courses index page and get all dept URLs
  2. For each dept page, parse all course blocks (h3/h4 with code+name, p for description)

Run:
    python3 scrape_gvltec.py --test    # first 3 depts only
    python3 scrape_gvltec.py           # full scrape
Output:
    ccri_courses.csv
"""

import asyncio, csv, re, sys, time
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "https://catalog.ccri.edu"
INDEX_URL   = f"{BASE_URL}/course-descriptions/"
OUTPUT      = "ccri_courses.csv"
SCHOOL_NAME = "Community College of Rhode Island"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.ccri.edu/course-descriptions/"

FIELDNAMES  = ["School Name","Type","Program Name","Credential",
               "Course Code","Course Name","Description","Prerequisites"]


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""

def parse_dept_html(html, dept_name):
    """Parse all courses from a CCRI department page HTML."""
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    for block in soup.find_all("div", class_=lambda c: c and "courseblock" in c and "courseblockextra" not in c):
        # Code: span.detail-code
        code_el = block.find("span", class_=lambda c: c and "detail-code" in c)
        # Title: span.detail-title
        title_el = block.find("span", class_=lambda c: c and "detail-title" in c)
        # Description: span.detail-cobj_description
        desc_el  = block.find("span", class_=lambda c: c and "detail-cobj_description" in c)

        if not code_el:
            continue

        code = clean(code_el.get_text())
        name = clean(title_el.get_text()).lstrip("- ").strip() if title_el else ""
        # Strip "(N Credits)" from name if it leaked in
        name = re.sub(r"\s*\(\d+\s*Credits?\)\s*$", "", name, flags=re.IGNORECASE).strip()

        full_desc = clean(desc_el.get_text(" ")) if desc_el else ""
        # Strip "Lecture: N hours" / "Lab: N hours" trailing
        full_desc = re.sub(r"\s*(?:Lecture|Lab|Clinical)\s*:\s*\d+\s*hours?\s*$", "",
                           full_desc, flags=re.IGNORECASE).strip()
        full_desc = re.sub(r"\s*(?:Lecture|Lab|Clinical)\s*:\s*\d+\s*hours?",
                           "", full_desc, flags=re.IGNORECASE).strip()

        desc = clean(full_desc)

        # Prereqs: span.detail-prereqs (contains links with course codes)
        prereq_el = block.find("span", class_=lambda c: c and "detail-prereqs" in c)
        if prereq_el:
            codes = [clean(a.get_text()) for a in prereq_el.find_all("a")
                     if re.match(r"[A-Z]{2,6}\s+\d{3,4}", clean(a.get_text()))]
            prereqs = ", ".join(codes) if codes else extract_prereqs(clean(prereq_el.get_text()))
        else:
            prereqs = extract_prereqs(full_desc)
            if prereqs:
                desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", full_desc,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)

        # Also check courseblockextra for prereqs
        extras = block.find_all("div", class_=lambda c: c and "courseblockextra" in c)
        for ex in extras:
            txt = clean(ex.get_text())
            if re.match(r"prerequisite", txt, re.IGNORECASE) and not prereqs:
                prereqs = extract_prereqs(txt)

        if code:
            courses.append({
                "code": code, "name": name,
                "desc": desc, "prereqs": prereqs,
                "program": dept_name,
            })

    return courses


async def main():
    test_mode = "--test" in sys.argv
    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    if test_mode: print("Mode:    TEST (3 depts)")
    print("="*60+"\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx     = await browser.new_context(user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"))
        page = await ctx.new_page()

        # Step 1: Get all department URLs
        print("Step 1: Loading index page...")
        await page.goto(INDEX_URL, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)
        html  = await page.content()
        soup  = BeautifulSoup(html, "html.parser")

        depts = []
        seen  = set()
        prefix = f"{BASE_URL}/course-descriptions/"
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not href.startswith("http"): href = BASE_URL + href
            txt  = clean(a.get_text())
            if (href.startswith(prefix) and
                href != INDEX_URL and
                href.rstrip("/") != INDEX_URL.rstrip("/") and
                href not in seen):
                # Dept pages: one level like /course-descriptions/acc/
                rel = href[len(prefix):].rstrip("/")
                if "/" not in rel and rel and not rel.endswith(".pdf"):
                    seen.add(href)
                    prog = txt.split(" -​ ", 1)[1].strip() if " -​ " in txt else (
                           txt.split(" - ", 1)[1].strip() if " - " in txt else txt)
                    depts.append({"name": prog, "url": href})

        print(f"  Found {len(depts)} departments")
        for d in depts[:5]: print(f"    {d['name']} -> {d['url']}")
        print()

        if test_mode:
            depts = depts[:3]

        # Step 2: Scrape each department page
        print(f"Step 2: Scraping {len(depts)} department pages...")
        all_rows = []
        for i, dept in enumerate(depts, 1):
            print(f"  [{i:3d}/{len(depts)}] {dept['name']:40s}", end=" ", flush=True)
            await page.goto(dept["url"], wait_until="networkidle", timeout=30000)
            await asyncio.sleep(1)
            courses = parse_dept_html(await page.content(), dept["name"])
            print(f"{len(courses)} courses")
            for c in courses:
                all_rows.append({
                    "School Name":   SCHOOL_NAME,
                    "Type":          SCHOOL_TYPE,
                    "Program Name":  c["program"],
                    "Credential":    "",
                    "Course Code":   c["code"],
                    "Course Name":   c["name"],
                    "Description":   c["desc"],
                    "Prerequisites": c["prereqs"],
                })
            await asyncio.sleep(0.5)

        await browser.close()

    print(f"\n{'='*60}\nTotal: {len(all_rows)} courses")
    if all_rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader(); w.writerows(all_rows)
        print(f"Saved → {OUTPUT}")
    elif all_rows:
        print("\nSample:")
        for r in all_rows[:5]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:20]:20s} | {r['Course Name'][:35]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")

if __name__ == "__main__":
    asyncio.run(main())