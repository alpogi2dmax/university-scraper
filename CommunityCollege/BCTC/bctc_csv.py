"""
Kentucky Community and Technical College System (KCTCS) — Course Scraper → CSV
Catalog: https://catalog.kctcs.edu/course-search/
System:  Courseleaf FOSE SPA

DISCOVERED API:
  Search:  POST /api/?page=fose&route=search&subject=ACC
           body: {"other":{"srcdb":""},"criteria":[{"field":"subject","value":"ACC"}]}
           response: {"srcdb":"2025","count":N,"results":[{"key":"302","code":"ACC 201","title":"..."},...]}

  Detail:  POST /api/?page=fose&route=details&key=302
           body: {"key":"302","srcdb":"2025"}
           response: (likely full course with description + prereqs)

Strategy:
  1. Playwright loads page once → gets cookies + session
  2. requests.Session hits search API per subject → gets keys
  3. requests.Session hits detail API per key → gets description + prereqs

Run:
    python3 scrape_kctcs.py --test    # first 5 subjects
    python3 scrape_kctcs.py           # full scrape (~257 subjects)
Output:
    kctcs_courses.csv
"""

import asyncio
import csv
import json
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE_URL    = "https://catalog.kctcs.edu"
CATALOG_URL = "https://catalog.kctcs.edu/course-search/"
API_URL     = "https://catalog.kctcs.edu/course-search/api/"
OUTPUT      = "kctcs_courses.csv"
SCHOOL_NAME = "Kentucky Community and Technical College System"
SCHOOL_TYPE = "Community College System"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SEARCH_PAYLOAD_TEMPLATE = {
    "other":    {"srcdb": ""},
    "criteria": [{"field": "subject", "value": "ACC"}],
}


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
        codes = re.findall(r"\b([A-Z&\-]{2,6}\s*\d{3,4}[A-Z]?)\b", prereq_text)
        if codes:
            return ", ".join(clean(c) for c in codes)
        return clean(prereq_text[:200])
    return ""


def parse_subjects_from_html(html):
    soup = BeautifulSoup(html, "html.parser")
    subjects = []
    for opt in soup.select("option[value]"):
        val  = opt.get("value", "").strip()
        text = clean(opt.get_text())
        if not val or val.lower() in ("", "-"):
            continue
        if " - " in text:
            parts = text.split(" - ", 1)
            code  = parts[0].strip()
            name  = parts[1].strip()
        else:
            code = val
            name = text
        subjects.append({"code": code, "name": name})
    return subjects


# ── Phase 1: Playwright boot — get session cookies ────────────────────────────

async def boot_session():
    from playwright.async_api import async_playwright

    print("  Launching browser to prime session...")
    cookies  = {}
    subjects = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        await page.goto(CATALOG_URL, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)

        html     = await page.content()
        subjects = parse_subjects_from_html(html)
        print(f"    {len(subjects)} subjects found in dropdown")

        pw_cookies = await context.cookies()
        cookies    = {c["name"]: c["value"] for c in pw_cookies}
        print(f"    Cookies: {list(cookies.keys())}")

        await browser.close()

    return cookies, subjects


# ── Phase 2: requests.Session API calls ──────────────────────────────────────

def build_session(cookies):
    sess = requests.Session()
    sess.headers.update({
        "User-Agent":   "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept":       "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/json",
        "Referer":      CATALOG_URL,
        "X-Requested-With": "XMLHttpRequest",
    })
    for name, value in cookies.items():
        sess.cookies.set(name, value, domain="catalog.kctcs.edu")
    return sess


def search_subject(sess, subject_code):
    """POST search for a subject → (list of {key, code, title}, srcdb)."""
    payload = {
        "other":    {"srcdb": ""},
        "criteria": [{"field": "subject", "value": subject_code}],
    }
    url = f"{API_URL}?page=fose&route=search&subject={subject_code}"
    r   = sess.post(url, json=payload, timeout=20)
    if r.status_code != 200:
        return [], "", r.status_code
    data   = r.json()
    srcdb  = data.get("srcdb", "2025")
    return data.get("results", []), srcdb, 200


def fetch_detail(sess, key, srcdb="2025"):
    """
    POST detail for a course key → full course data with description.
    Courseleaf FOSE detail route with correct payload shape.
    """
    url = f"{API_URL}?page=fose&route=details&key={key}"
    # Try payload variations — FOSE needs srcdb to match
    payloads = [
        {"key": key, "srcdb": srcdb, "group": "code"},
        {"key": key, "srcdb": srcdb},
        {"key": key, "srcdb": "", "group": "code"},
        {"srcdb": srcdb, "key": key},
        {"criteria": [{"field": "key", "value": key}], "other": {"srcdb": srcdb}},
    ]
    for payload in payloads:
        r = sess.post(url, json=payload, timeout=20)
        if r.status_code == 200:
            try:
                data = r.json()
                if data and "fatal" not in str(data):
                    return data, "details"
            except Exception:
                pass
    return None, None


def parse_detail(detail, result, subject_name):
    """Build a CSV row from the detail response + base result."""
    code = clean(result.get("code") or "")
    name = clean(result.get("title") or "")

    if not detail or detail == {}:
        # No detail available — use what we have from search
        return {
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  subject_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   "",
            "Prerequisites": "",
        }

    # Detail fields — Courseleaf FOSE uses various key names
    if isinstance(detail, list):
        detail = detail[0] if detail else {}

    desc = clean(
        detail.get("description") or detail.get("long_desc") or
        detail.get("desc") or detail.get("courseDescription") or
        detail.get("crse_desc") or ""
    )
    # Some FOSE instances put desc in HTML
    if "<" in desc:
        desc = clean(BeautifulSoup(desc, "html.parser").get_text())

    prereqs = clean(
        detail.get("prerequisites") or detail.get("prereq") or
        detail.get("prereqs") or detail.get("preRequisites") or ""
    )
    if not prereqs and desc:
        prereqs = extract_prereqs(desc)
        if prereqs:
            desc = re.split(r"\bPrerequisite[s]?\s*[:\-]", desc,
                            maxsplit=1, flags=re.IGNORECASE)[0]
            desc = clean(desc)

    # Use name/code from detail if richer
    code = clean(detail.get("code") or code)
    name = clean(detail.get("title") or detail.get("crse_title") or name)

    return {
        "School Name":   SCHOOL_NAME,
        "Type":          SCHOOL_TYPE,
        "Program Name":  subject_name,
        "Credential":    "",
        "Course Code":   code,
        "Course Name":   name,
        "Description":   desc,
        "Prerequisites": prereqs,
    }


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    test_mode = "--test" in sys.argv

    print("=" * 60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}")
    if test_mode:
        print("Mode:    TEST (5 subjects)")
    print("=" * 60)
    print()

    # Phase 1: boot
    print("Step 1: Priming session...")
    cookies, subjects = await boot_session()
    print(f"  {len(subjects)} subjects, {len(cookies)} cookies\n")

    if test_mode:
        subjects = subjects[:5]

    sess = build_session(cookies)

    # Phase 2: search + detail
    print(f"Step 2: Scraping {len(subjects)} subjects...")
    all_rows    = []
    detail_route_found = None   # cache once we find it
    first_detail_printed = False

    for i, subj in enumerate(subjects, 1):
        code = subj["code"]
        name = subj["name"]
        print(f"  [{i:3d}/{len(subjects)}] {code:8s} {name}", end=" ", flush=True)

        results, srcdb, status = search_subject(sess, code)
        if status != 200:
            print(f"✗ HTTP {status}")
            continue

        if not results:
            print("→ 0 courses")
            continue

        print(f"→ {len(results)} courses", end=" ", flush=True)

        # Fetch detail for each course
        subject_rows = []
        for result in results:
            key = str(result.get("key", ""))
            if not key:
                subject_rows.append(parse_detail({}, result, name))
                continue

            detail, route = fetch_detail(sess, key, srcdb=srcdb)

            # Print first detail response for debugging
            if not first_detail_printed:
                first_detail_printed = True
                print(f"\n    [First detail] route={route!r} key={key}")
                print(f"    Response: {str(detail)[:600]}")

            if route and not detail_route_found:
                detail_route_found = route

            subject_rows.append(parse_detail(detail or {}, result, name))
            time.sleep(0.1)

        all_rows.extend(subject_rows)
        print(f"✓")
        time.sleep(0.3)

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
        print("✗ No courses found.")


if __name__ == "__main__":
    asyncio.run(main())