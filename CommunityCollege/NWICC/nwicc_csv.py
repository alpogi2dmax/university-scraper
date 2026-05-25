"""
Northwest Iowa Community College (NWICC) — Course Scraper → CSV
Catalog: https://myselfservice.nwicc.edu/Student/Courses
System:  Ellucian Self-Service + Knockout.js

Strategy:
  1. Playwright loads the page once → captures cookies, CSRF token, and
     the subjects JSON from the intercepted GetCatalogAdvancedSearch response
  2. Transfer cookies to a requests.Session
  3. requests.Session POSTs to PostSearchCriteria for each subject (fast, no browser)

Run:
    python3 scrape_nwicc.py --test    # first 3 subjects
    python3 scrape_nwicc.py           # full scrape
Output:
    nwicc_courses.csv
"""

import asyncio
import csv
import json
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE_URL    = "https://myselfservice.nwicc.edu"
CATALOG_URL = "https://myselfservice.nwicc.edu/Student/Courses"
SEARCH_EP   = "https://myselfservice.nwicc.edu/Student/Courses/PostSearchCriteria"
OUTPUT      = "nwicc_courses.csv"
SCHOOL_NAME = "Northwest Iowa Community College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereqs(text):
    if not text:
        return ""
    m = re.split(r"\bPrerequisite[s]?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = re.split(
            r"\b(Corequisite|Note:|Credit hours|This course)",
            m[1], maxsplit=1, flags=re.IGNORECASE
        )[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,8}[\s\-]?\d{3,4}[A-Z]?)\b", prereq_text)
        if codes:
            return ", ".join(clean(c) for c in codes)
        return clean(prereq_text[:200])
    return ""


# ── Phase 1: Playwright boot — get session state ──────────────────────────────

async def boot_session():
    """
    Load the catalog page once in Playwright.
    Capture: cookies, CSRF token (from KO-rendered DOM), subjects (from API response).
    Returns (cookies_dict, csrf_token, subjects_list).
    """
    from playwright.async_api import async_playwright

    print("  Launching browser to prime session...")
    csrf      = ""
    subjects  = []
    cookies   = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "Chrome/124.0.0.0 Safari/537.36",
        )
        page = await context.new_page()

        # Intercept the subjects API response
        async def on_response(resp):
            nonlocal subjects
            if "GetCatalogAdvancedSearch" in resp.url and resp.status == 200:
                try:
                    data = await resp.json()
                    raw  = data.get("Subjects", data if isinstance(data, list) else [])
                    subjects = [
                        {"code": s["Code"], "name": s["Description"]}
                        for s in raw if s.get("ShowInCourseSearch", True)
                    ]
                    print(f"    Captured {len(subjects)} subjects from API")
                except Exception as e:
                    print(f"    Subject capture error: {e}")

        page.on("response", on_response)

        await page.goto(CATALOG_URL, wait_until="domcontentloaded", timeout=60000)

        # Wait for Knockout to render the form
        print("    Waiting for Knockout form...")
        for _ in range(20):
            count = await page.evaluate(
                "() => document.querySelectorAll('#submit-search-form').length"
            )
            if count > 0:
                break
            await asyncio.sleep(1)
        await asyncio.sleep(1)

        # Extract CSRF token from rendered DOM
        csrf = await page.evaluate("""() => {
            const el = document.querySelector('input[name="__RequestVerificationToken"]');
            if (el) return el.value;
            const meta = document.querySelector('meta[name="RequestVerificationToken"]');
            if (meta) return meta.getAttribute('content');
            // Knockout sometimes stores it in a JS variable
            if (window.__RequestVerificationToken) return window.__RequestVerificationToken;
            return '';
        }""")
        if csrf:
            print(f"    CSRF token: {csrf[:30]}...")
        else:
            print("    CSRF token: not found in DOM")

        # Grab all cookies from the browser context
        pw_cookies = await context.cookies()
        cookies = {c["name"]: c["value"] for c in pw_cookies}
        print(f"    Cookies: {list(cookies.keys())}")

        await browser.close()

    return cookies, csrf, subjects


# ── Phase 2: requests.Session search ─────────────────────────────────────────

def build_session(cookies, csrf):
    """Build a requests.Session with the browser's cookies + headers."""
    sess = requests.Session()
    sess.headers.update({
        "User-Agent":            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept":                "application/json, text/javascript, */*; q=0.01",
        "Accept-Language":       "en-US,en;q=0.9",
        "Content-Type":          "application/json",
        "X-Requested-With":      "XMLHttpRequest",
        "Referer":               CATALOG_URL,
        "RequestVerificationToken": csrf,
    })
    for name, value in cookies.items():
        sess.cookies.set(name, value, domain="myselfservice.nwicc.edu")
    return sess


def search_subject(sess, subject_code, page_num=1):
    payload = {
        "keyword": None,
        "terms": [],
        "requirement": None,
        "subrequirement": None,
        "courseIds": None,
        "sectionIds": None,
        "requirementText": None,
        "subrequirementText": "",
        "group": None,
        "startTime": None,
        "endTime": None,
        "openSections": None,
        "subjects": [],
        "academicLevels": [],
        "courseLevels": [],
        "synonyms": [],
        "courseTypes": [],
        "topicCodes": [],
        "days": [],
        "locations": [],
        "faculty": [],
        "onlineCategories": None,
        "keywordComponents": [
            {"subject": subject_code, "courseNumber": "", "section": "", "synonym": ""}
        ],
        "startDate": None,
        "endDate": None,
        "startsAtTime": None,
        "endsByTime": None,
        "pageNumber": page_num,
        "sortOn": "SectionName",
        "sortDirection": "Ascending",
        "subjectsBadge": [], "locationsBadge": [], "termFiltersBadge": [],
        "daysBadge": [], "facultyBadge": [], "academicLevelsBadge": [],
        "courseLevelsBadge": [], "courseTypesBadge": [], "topicCodesBadge": [],
        "onlineCategoriesBadge": [], "openSectionsBadge": "",
        "openAndWaitlistedSectionsBadge": "",
        "subRequirementText": None,
        "quantityPerPage": 500,
        "openAndWaitlistedSections": None,
        "searchResultsView": "CatalogListing",
    }
    r = sess.post(SEARCH_EP, json=payload, timeout=30)
    if r.status_code != 200:
        return None, r.status_code
    try:
        return r.json(), 200
    except Exception:
        return r.text, 200


def parse_results(data, subject_name, subject_code, first=False):
    """Parse PostSearchCriteria response. Prints raw structure on first call."""
    if first:
        raw = str(data)
        print(f"\n  RAW RESPONSE (first 600 chars):\n  {raw[:600]}\n")
        if isinstance(data, dict):
            print(f"  Top-level keys: {list(data.keys())}")

    rows = []
    seen = set()

    # Unwrap envelope
    if isinstance(data, dict):
        for key in ["Sections", "CourseResults", "Courses", "courses",
                    "sections", "Results", "results", "data", "Items"]:
            if key in data and isinstance(data[key], list):
                data = data[key]
                break

    if isinstance(data, str):
        return parse_html_results(data, subject_name)

    if not isinstance(data, list):
        return []

    for item in data:
        if not isinstance(item, dict):
            continue

        subj = clean(item.get("SubjectCode") or item.get("Subject") or
                     item.get("subjectCode") or subject_code)
        num  = clean(str(item.get("Number") or item.get("CourseNumber") or
                         item.get("CatalogNumber") or item.get("number") or ""))
        code = f"{subj}-{num}".strip("-")
        if not code or code == "-":
            code = clean(item.get("Code") or item.get("code") or "")
        if not code or code in seen:
            continue
        seen.add(code)

        name = clean(
            item.get("Title") or item.get("CourseName") or item.get("Name") or
            item.get("title") or item.get("name") or ""
        )
        desc = clean(
            item.get("Description") or item.get("CourseDescription") or
            item.get("description") or ""
        )
        prereqs = clean(
            item.get("Prerequisites") or item.get("PrerequisiteDescription") or
            item.get("prerequisites") or ""
        )
        if not prereqs and desc:
            prereqs = extract_prereqs(desc)
            if prereqs:
                desc = re.split(r"\bPrerequisite[s]?\s*[:\-]", desc,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)

        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   desc,
            "Prerequisites": prereqs,
        })

    return rows


def parse_html_results(html, subject_name):
    soup  = BeautifulSoup(html, "html.parser")
    rows  = []
    seen  = set()
    blocks = soup.select(
        "tr.course-section-row, .esg-course-result, [data-course-id], "
        "tr[data-catalog-course-id], .catalog-course, .course-listing-item"
    ) or soup.select("table tbody tr")

    for block in blocks:
        text = clean(block.get_text(" "))
        m = re.search(r"\b([A-Z]{2,8})[\s\-](\d{3,4}[A-Z]?)\b", text)
        if not m:
            continue
        code = f"{m.group(1)}-{m.group(2)}"
        if code in seen:
            continue
        seen.add(code)
        after = text[m.end():].strip().lstrip("- ")
        parts = re.split(r"\s{2,}|\||\t", after)
        name  = clean(parts[0]) if parts else ""
        desc  = " ".join(clean(p) for p in parts[1:] if len(p) > 10)
        prereqs = extract_prereqs(desc or text)
        if prereqs:
            desc = re.split(r"\bPrerequisite[s]?\s*[:\-]", desc,
                            maxsplit=1, flags=re.IGNORECASE)[0]
        rows.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   clean(desc),
            "Prerequisites": prereqs,
        })
    return rows


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    test_mode = "--test" in sys.argv

    print("=" * 60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    if test_mode:
        print("Mode:    TEST (3 subjects)")
    print("=" * 60)

    # Phase 1: boot session via Playwright
    print("\nStep 1: Priming session with Playwright...")
    cookies, csrf, subjects = await boot_session()

    if not subjects:
        print("  ✗ No subjects captured. Exiting.")
        return
    print(f"  {len(subjects)} subjects, {len(cookies)} cookies, csrf={'yes' if csrf else 'no'}")

    if test_mode:
        subjects = subjects[:3]

    # Phase 2: bulk search via requests
    print("\nStep 2: Searching via requests.Session...")
    sess     = build_session(cookies, csrf)
    all_rows = []

    for i, subj in enumerate(subjects, 1):
        print(f"  [{i:3d}/{len(subjects)}] {subj['code']:8s} {subj['name']}", end=" ", flush=True)

        data, status = search_subject(sess, subj["code"])
        if status != 200 or data is None:
            print(f"✗ HTTP {status}")
            continue

        rows = parse_results(data, subj["name"], subj["code"], first=(i == 1))
        unique_rows = list({r["Course Code"]: r for r in rows}.values())
        print(f"→ {len(unique_rows)} courses")
        all_rows.extend(unique_rows)
        time.sleep(0.35)

    print(f"\n{'='*60}")
    print(f"Total: {len(all_rows)} courses")

    if all_rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"Saved → {OUTPUT}")
    elif all_rows:
        print("\nSample:")
        for r in all_rows[:8]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:22]:22s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")
    else:
        print("✗ No courses extracted. Check RAW RESPONSE above for correct field names.")


if __name__ == "__main__":
    asyncio.run(main())