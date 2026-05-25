"""
Michigan State University — Course Catalog Scraper v2
Catalog: https://reg.msu.edu/Courses/Request.aspx
System:  ASP.NET with Incapsula WAF — requires Playwright (real browser)

HTML structure (confirmed):
  <div class="col-md-10">
    <h3>AAAS 100 Course Name</h3>
    <div class="row test-contentCourseDesc">...</div>
    <div class="row test-contentCourseDesc">...</div>
    <h3>AAAS 200 Course Name</h3>   ← next course, stop here
    <div class="row test-contentCourseDesc">...</div>
    ...
  </div>

So: walk h3.next_sibling, stop at next h3.

Run:
    python3 msu_v2.py test
    python3 msu_v2.py
"""

import asyncio
import csv
import re
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

FORM_URL    = "https://reg.msu.edu/Courses/Request.aspx"
OUTPUT      = "msu_courses.csv"
SCHOOL_NAME = "Michigan State University"
SCHOOL_TYPE = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,5}\s+\d{3}[A-Z]?)\b", text)
    seen, result = set(), []
    for c in [clean(x) for x in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_courses(html, subject_code, subject_name):
    soup = BeautifulSoup(html, "html.parser")
    HEADING_RE = re.compile(r"^([A-Z]{2,5}\s+\d{3}[A-Z]?)\s+(.+)$")
    versions = {}

    for h in soup.find_all("h3"):
        h_text = clean(h.get_text())
        m = HEADING_RE.match(h_text)
        if not m:
            continue
        code = clean(m.group(1))
        name = clean(m.group(2))
        if not code.startswith(subject_code):
            continue

        description = prereq_text = effective = ""

        # All course data rows are siblings of h3 inside the same col-md-10
        # Stop when we hit the next h3
        sib = h.next_sibling
        while sib:
            sib_name = getattr(sib, "name", None)

            if sib_name == "h3":
                break  # next course starts here

            if sib_name == "div" and "test-contentCourseDesc" in sib.get("class", []):
                label_el = sib.select_one("div.col-md-3")
                value_el = sib.select_one("div.col-md-7")
                if label_el and value_el:
                    label = clean(label_el.get_text()).rstrip(":").lower()
                    value = clean(value_el.get_text())
                    if label == "description":
                        description = value
                    elif "prerequisite" in label or "requisite" in label:
                        prereq_text = value
                    elif label == "effective dates":
                        effective = value

            sib = sib.next_sibling

        versions.setdefault(code, []).append({
            "code": code, "name": name,
            "description": description,
            "prerequisites": prereq_text,
            "effective": effective,
        })

    courses = []
    for code, vlist in versions.items():
        open_v = [v for v in vlist if "Open" in v["effective"]]
        best   = open_v[-1] if open_v else vlist[-1]
        courses.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   best["code"],
            "Course Name":   best["name"],
            "Description":   best["description"],
            "Prerequisites": extract_prereqs(best["prerequisites"]),
        })
    return courses


async def run(test_mode=False):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
            locale="en-US",
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = await context.new_page()

        print(f"Loading {FORM_URL}...")
        await page.goto(FORM_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)
        print(f"Page title: {await page.title()}")

        options = await page.evaluate("""() => {
            const s = Array.from(document.querySelectorAll('select'))
                .find(s => Array.from(s.options).some(o => o.value === 'CSE'));
            if (!s) return [];
            return Array.from(s.options).map(o => ({value: o.value, text: o.text.trim()}));
        }""")

        subjects = []
        for opt in options:
            val, text = opt["value"].strip(), opt["text"].strip()
            if not val or val == "(select)" or re.match(r"^[A-Z] - All", text) or text.lower() == "(select)":
                continue
            name = text.split(" - ", 1)[1].strip() if " - " in text else text
            subjects.append((val, name))

        print(f"Found {len(subjects)} subjects")
        if test_mode:
            # Test with CSE (has real course code prereqs) and AAAS
            subjects = [s for s in subjects if s[0] in ("AAAS", "CSE")][:2]
            print(f"TEST MODE — {[s[0] for s in subjects]}\n")

        all_courses = []

        for i, (code, name) in enumerate(subjects, 1):
            print(f"[{i:3d}/{len(subjects)}] {code:8s} {name}...", end=" ", flush=True)
            try:
                await page.select_option(
                    "select[name='ctl00$MainContent$ddlSubjectCode']", value=code
                )
                await asyncio.sleep(0.3)
                await page.click("input[name='ctl00$MainContent$btnSubmit']")
                await page.wait_for_load_state("networkidle", timeout=20000)
                await asyncio.sleep(1)

                html    = await page.content()
                courses = parse_courses(html, code, name)
                all_courses.extend(courses)
                print(f"{len(courses)} courses")

                if test_mode:
                    for c in courses[:4]:
                        print(
                            f"    {c['Course Code']:12s} | {c['Course Name'][:40]:40s}"
                            f" | desc: {c['Description'][:40] or '—'}"
                            f" | prereqs: {c['Prerequisites'] or '—'}"
                        )

                await asyncio.sleep(0.5)

            except Exception as e:
                print(f"ERROR — {e}")
                try:
                    await page.goto(FORM_URL, wait_until="networkidle", timeout=20000)
                    await asyncio.sleep(1)
                except Exception:
                    pass

        await browser.close()

        if not test_mode:
            with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                writer.writerows(all_courses)
            print(f"\nDone! Saved {len(all_courses):,} courses to {OUTPUT}")
        else:
            print(f"\nTEST COMPLETE — {len(all_courses)} courses")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    asyncio.run(run(test_mode))