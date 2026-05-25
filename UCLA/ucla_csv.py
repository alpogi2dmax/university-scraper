"""
University of California, Los Angeles — Course Catalog Scraper
Catalog:  https://catalog.registrar.ucla.edu/
System:   CourseLoop (React SPA) — requires Playwright
Output:   ucla_courses.csv

The catalog is a React SPA. Each subject area page is at:
  /browse/Subject Areas/<CODE>?siteYear=2024
Individual course pages are at:
  /course/2024/<SUBJ><NUM>?siteYear=2024

Strategy:
  1. Load the "Subject Areas" browse index and collect all subject links
  2. For each subject, load the subject page and collect course links
  3. For each course, load the course detail page and extract fields

Install:
    pip install playwright
    playwright install chromium
Run:
    python scrape_ucla.py          # full scrape
    python scrape_ucla.py test     # first 3 subjects only
"""

import asyncio
import csv
import re
import sys
import time
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

CATALOG_BASE = "https://catalog.registrar.ucla.edu"
SITE_YEAR    = "2024"
INDEX_URL    = f"{CATALOG_BASE}/browse/Subject%20Areas?siteYear={SITE_YEAR}"
OUTPUT_FILE  = "ucla_courses.csv"

SCHOOL_NAME  = "University of California, Los Angeles"
SCHOOL_TYPE  = "Public University"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

# ── helpers ───────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str) -> str:
    """
    Pull UCLA-style course codes from a requisites string.
    UCLA format: 'Computer Science 31', 'Mathematics 31A', 'Physics 1A'
    Also handles short codes like 'COM SCI 31', 'MATH 31A'.
    """
    if not text:
        return ""
    # Match patterns like "COM SCI 31", "MATH 31A", "Physics 1A"
    codes = re.findall(
        r"\b([A-Z][A-Z &]{1,20}\s+\d+[A-Z]{0,2})\b",
        text,
    )
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── page helpers ──────────────────────────────────────────────────────────────

async def wait_and_get(page, url: str, wait_selector: str, timeout: int = 20000) -> bool:
    """Navigate to url and wait for wait_selector to appear. Returns True on success."""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_selector(wait_selector, timeout=timeout)
        return True
    except PlaywrightTimeout:
        return False
    except Exception:
        return False


# ── step 1: subject index ─────────────────────────────────────────────────────

async def get_subject_links(page) -> list[tuple[str, str]]:
    """
    Returns [(subject_name, full_url), ...] from the Subject Areas browse page.
    Subject links appear as <a> elements pointing to /browse/Subject Areas/<CODE>
    """
    print(f"Loading subject index: {INDEX_URL}")
    ok = await wait_and_get(page, INDEX_URL, "a[href*='Subject%20Areas']", timeout=25000)
    if not ok:
        # Try a slightly longer wait
        await asyncio.sleep(3)

    await asyncio.sleep(2)  # let React finish rendering

    links = await page.evaluate("""() => {
        const anchors = Array.from(document.querySelectorAll('a[href]'));
        return anchors
            .filter(a => a.href.includes('Subject%20Areas') || a.href.includes('Subject Areas'))
            .filter(a => {
                // Must have a subject code segment: /browse/Subject Areas/SOMETHING
                const parts = decodeURIComponent(a.href).split('Subject Areas/');
                return parts.length > 1 && parts[1].trim().length > 0;
            })
            .map(a => ({
                href: a.href,
                text: a.innerText.trim()
            }));
    }""")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()
    for link in links:
        href = link["href"]
        text = clean(link["text"])
        if href in seen or not text:
            continue
        seen.add(href)
        subjects.append((text, href))

    return subjects


# ── step 2: course links from a subject page ──────────────────────────────────

async def get_course_links(page, subject_url: str) -> list[tuple[str, str]]:
    """
    Returns [(course_code_or_title, course_url), ...] from a subject page.
    Course links point to /course/2024/<SLUG>
    """
    ok = await wait_and_get(page, subject_url, "a[href*='/course/']", timeout=20000)
    if not ok:
        await asyncio.sleep(3)

    await asyncio.sleep(1.5)

    links = await page.evaluate("""() => {
        const anchors = Array.from(document.querySelectorAll('a[href]'));
        return anchors
            .filter(a => a.href.includes('/course/'))
            .map(a => ({
                href: a.href,
                text: a.innerText.trim()
            }));
    }""")

    courses: list[tuple[str, str]] = []
    seen: set[str] = set()
    for link in links:
        href = link["href"]
        if href in seen:
            continue
        seen.add(href)
        courses.append((clean(link["text"]), href))

    return courses


# ── step 3: scrape individual course page ─────────────────────────────────────

async def scrape_course(page, course_url: str, subject_name: str) -> dict | None:
    """
    Scrape a single course detail page.
    CourseLoop course pages render fields like:
      - Course title heading: "Computer Science 31. Introduction to Computer Science I"
      or the code + name in separate elements
      - Units
      - Description paragraph
      - Requisites / Enforced Requisites section
    """
    ok = await wait_and_get(page, course_url, "h1, h2, .course-title, [class*='title']", timeout=20000)
    if not ok:
        return None

    await asyncio.sleep(1)

    # Extract page text structure
    data = await page.evaluate("""() => {
        // Try to get the main content area
        const body = document.body.innerText;

        // Heading: usually an h1 or h2 with "SUBJECT NUM. Title"
        const headings = Array.from(document.querySelectorAll('h1, h2, h3'))
            .map(h => h.innerText.trim())
            .filter(t => t.length > 0);

        // All paragraphs / text blocks
        const paras = Array.from(document.querySelectorAll('p, li, [class*="description"], [class*="requisite"]'))
            .map(el => el.innerText.trim())
            .filter(t => t.length > 5);

        // Look for specific labeled sections
        const allText = document.body.innerText;

        return { headings, paras, allText };
    }""")

    all_text: str = data.get("allText", "")
    headings: list[str] = data.get("headings", [])

    # ── parse course code + name from URL slug or heading ─────────────────────
    # URL slug: /course/2024/COMSCI31  or /course/2024/PHYSICS5C
    slug_match = re.search(r"/course/\d+/([A-Z0-9]+)(?:\?|$)", course_url)
    url_slug = slug_match.group(1) if slug_match else ""

    code = ""
    name = ""

    # Try to find "SUBJECT NUM. Title" in headings
    # e.g. "Computer Science 31. Introduction to Computer Science I"
    # or   "COM SCI 31. Introduction to Computer Science I"
    for h in headings:
        m = re.match(
            r"^([A-Z][A-Za-z ,&/]+?\s+\d+[A-Z]{0,2}(?:/[A-Z]+\s+\d+[A-Z]{0,2})?)\s*[\.·]\s*(.+)$",
            h.strip(),
        )
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2))
            break

    # Fallback: build code from URL slug (e.g. COMSCI31 → COM SCI 31)
    if not code and url_slug:
        num_m = re.search(r"(\d+[A-Z]{0,2})$", url_slug)
        if num_m:
            num = num_m.group(1)
            subj_raw = url_slug[: -len(num)]
            code = f"{subj_raw} {num}"

    # ── extract description ────────────────────────────────────────────────────
    description = ""
    prereqs = ""

    # Walk through the all_text looking for labeled sections
    # Common UCLA catalog labels:
    req_labels = [
        "Requisites:", "Enforced Requisites:", "Prerequisite:", "Prerequisites:",
        "Corequisite:", "Corequisites:", "Requisite:",
    ]

    desc_labels = ["Description", "Course Description"]

    lines = [clean(l) for l in all_text.split("\n") if clean(l)]

    i = 0
    capturing_desc = False
    capturing_req  = False

    for i, line in enumerate(lines):
        # Skip short nav/UI lines
        if len(line) < 15 and not any(c.isalpha() for c in line):
            continue

        # Detect requisite section
        if any(line.startswith(lbl) or line == lbl.rstrip(":") for lbl in req_labels):
            capturing_req  = True
            capturing_desc = False
            # Text may be on same line after the label
            for lbl in req_labels:
                if line.startswith(lbl):
                    req_text = line[len(lbl):].strip()
                    if req_text:
                        prereqs += " " + req_text
            continue

        if capturing_req:
            # Stop at next section header or empty-ish line signals end
            if re.match(r"^[A-Z][a-z ]+:", line) and len(line) < 60:
                capturing_req = False
            else:
                prereqs += " " + line
                # One section only
                if len(prereqs) > 400:
                    capturing_req = False
            continue

    # Simpler approach: regex scan the full text for known section labels
    # Description: everything between "Description" marker and next section
    desc_match = re.search(
        r"(?:Description\s*\n)(.*?)(?=\n(?:Units|Requisite|Enforced|Corequisite|Grading|Not open|Credit|Same as|Also|Overlaps|Formerly|\Z))",
        all_text, re.DOTALL | re.IGNORECASE,
    )
    if desc_match:
        description = clean(desc_match.group(1))

    # Fallback description: longest paragraph in paras that isn't a heading or nav element
    if not description:
        candidates = [
            p for p in data.get("paras", [])
            if len(p) > 50 and not p.startswith("UCLA") and "catalog" not in p.lower()
        ]
        if candidates:
            description = clean(max(candidates, key=len))

    # Requisites extraction
    req_match = re.search(
        r"(?:Enforced Requisite[s]?|Requisite[s]?|Prerequisite[s]?)\s*:\s*(.*?)(?=\n[A-Z][a-z]|\n\n|\Z)",
        all_text, re.DOTALL | re.IGNORECASE,
    )
    if req_match:
        prereqs = extract_prereqs(req_match.group(1))

    if not name:
        # Try to get name from first heading that looks like a title
        for h in headings:
            if len(h) > 5 and not h.startswith("General Catalog") and "UCLA" not in h:
                name = h
                break

    return {
        "School Name":   SCHOOL_NAME,
        "Type":          SCHOOL_TYPE,
        "Program Name":  subject_name,
        "Credential":    "",
        "Course Code":   code,
        "Course Name":   name,
        "Description":   description,
        "Prerequisites": prereqs,
    }


# ── main pipeline ─────────────────────────────────────────────────────────────

async def run(test_mode: bool = False):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )
        # Use two pages: one for navigation, one reused for courses
        nav_page    = await context.new_page()
        course_page = await context.new_page()

        # ── 1. Get subject list ────────────────────────────────────────────────
        subjects = await get_subject_links(nav_page)
        print(f"Found {len(subjects)} subjects")

        if test_mode:
            subjects = subjects[:3]
            print(f"TEST MODE — limiting to {len(subjects)} subjects\n")

        all_courses: list[dict] = []

        for s_idx, (subj_name, subj_url) in enumerate(subjects, 1):
            print(f"[{s_idx:3d}/{len(subjects)}] {subj_name}", flush=True)

            # ── 2. Get course links for this subject ───────────────────────────
            try:
                course_links = await get_course_links(nav_page, subj_url)
            except Exception as exc:
                print(f"  ERROR getting course links: {exc}")
                continue

            print(f"  → {len(course_links)} courses found")

            subject_courses: list[dict] = []

            for c_idx, (_, course_url) in enumerate(course_links, 1):
                try:
                    row = await scrape_course(course_page, course_url, subj_name)
                    if row:
                        subject_courses.append(row)
                        if test_mode:
                            print(
                                f"    {row['Course Code']:25s} | "
                                f"{row['Course Name'][:40]:40s} | "
                                f"prereqs: {row['Prerequisites'][:40] or '—'}"
                            )
                    await asyncio.sleep(0.3)
                except Exception as exc:
                    print(f"    course {c_idx} ERROR: {exc}")
                    await asyncio.sleep(1)

            all_courses.extend(subject_courses)
            print(f"  ✓ {len(subject_courses)} scraped")
            await asyncio.sleep(0.8)

        await browser.close()

        # ── 3. Write CSV ───────────────────────────────────────────────────────
        if not test_mode:
            with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                writer.writeheader()
                writer.writerows(all_courses)
            print(f"\n✅  Done! Saved {len(all_courses):,} courses → {OUTPUT_FILE}")
        else:
            print(f"\nTEST COMPLETE — {len(all_courses)} courses scraped (not saved to file)")


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    test_mode = len(sys.argv) > 1 and sys.argv[1] == "test"
    asyncio.run(run(test_mode=test_mode))