"""
Michigan State University — Course Catalog Scraper
Catalog: https://reg.msu.edu/Courses/Request.aspx
System:  ASP.NET with Incapsula WAF — requires Playwright (real browser)
Output:  msu_courses.csv

Run:
    python3 msu_scraper.py test     # first 3 subjects
    python3 msu_scraper.py          # full run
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


def clean(text: str) -> str:
    if not text:
        return ""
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


def parse_courses(html: str, subject_code: str, subject_name: str) -> list[dict]:
    """
    MSU structure (confirmed from debug):
      <div class="col-md-10">
        <h3>AAAS 200 Black Feminisms...</h3>
      </div>
      <div class="row test-contentCourseDesc">
        <div class="col-md-3"><strong>Prerequisite:</strong></div>
        <div class="col-md-7">Completion of Tier I Writing...</div>
      </div>
      ...

    So h3 is INSIDE div.col-md-10. The test-contentCourseDesc divs are
    siblings of div.col-md-10, NOT siblings of h3.
    We must walk h3.parent.next_sibling (not h3.next_sibling).
    """
    soup = BeautifulSoup(html, "html.parser")

    HEADING_RE = re.compile(r"^([A-Z]{2,5}\s+\d{3}[A-Z]?)\s+(.+)$")
    versions: dict[str, list[dict]] = {}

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

        # h3 is inside div.col-md-10 — walk its PARENT's siblings
        container = h.parent.parent   # div.row  
        sib = h.next_sibling

        while sib:
            sib_name = getattr(sib, "name", None)

            # Stop at next course heading
            if sib_name == "h3":
                break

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
            "code":          code,
            "name":          name,
            "description":   description,
            "prerequisites": prereq_text,
            "effective":     effective,
        })

    courses: list[dict] = []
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


async def run(test_mode: bool = False) -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            locale="en-US",
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = await context.new_page()

        print(f"Loading {FORM_URL}…")
        await page.goto(FORM_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)
        print(f"Page title: {await page.title()}")

        # Read subject list
        options = await page.evaluate("""() => {
            const selects = Array.from(document.querySelectorAll('select'));
            const s = selects.find(s =>
                Array.from(s.options).some(o => o.value === 'CSE')
            );
            if (!s) return [];
            return Array.from(s.options).map(o => ({value: o.value, text: o.text.trim()}));
        }""")

        subjects = []
        for opt in options:
            val  = opt["value"].strip()
            text = opt["text"].strip()
            if (not val or val == "(select)"
                    or re.match(r"^[A-Z] - All", text)
                    or text.lower() == "(select)"):
                continue
            name = text.split(" - ", 1)[1].strip() if " - " in text else text
            subjects.append((val, name))

        print(f"Found {len(subjects)} subjects")
        if test_mode:
            subjects = subjects[:3]
            print(f"TEST MODE — first {len(subjects)} subjects\n")

        all_courses: list[dict] = []

        for i, (code, name) in enumerate(subjects, 1):
            print(f"[{i:3d}/{len(subjects)}] {code:8s} {name}…", end=" ", flush=True)
            try:
                await page.select_option(
                    "select[name='ctl00$MainContent$ddlSubjectCode']",
                    value=code,
                )
                await asyncio.sleep(0.3)
                await page.click("input[name='ctl00$MainContent$btnSubmit']")
                await page.wait_for_load_state("networkidle", timeout=20000)
                await asyncio.sleep(1)

                html    = await page.content()
                courses = parse_courses(html, code, name)
                all_courses.extend(courses)
                print(f"{len(courses)} courses")

                if test_mode and courses:
                    for c in courses[:3]:
                        print(
                            f"    {c['Course Code']:12s} | "
                            f"{c['Course Name'][:45]:45s} | "
                            f"prereqs: {c['Prerequisites'][:50] or '—'}"
                        )

                await asyncio.sleep(0.5)

            except Exception as exc:
                print(f"ERROR — {exc}")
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
            print(f"\n✅  Done! Saved {len(all_courses):,} courses → {OUTPUT}")
        else:
            print(f"\nTEST COMPLETE — {len(all_courses)} courses (not saved)")


if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    asyncio.run(run(test_mode=test_mode))