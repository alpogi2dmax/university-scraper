"""
Community College of Aurora — Course Scraper → CSV (v2)
Catalog: https://ccaurora.smartcatalogiq.com/en/2024-2025/catalog/courses
System:  SmartCatalogIQ — JS-rendered from JSON, requires Playwright

Strategy:
  1. Use requests to walk the nav tree and collect all course URLs
     (nav links are server-rendered even without JS)
  2. Use Playwright to render each course detail page and extract content

Run:
    python3 scrape_ccaurora_v2.py --test    # first 3 subjects only
    python3 scrape_ccaurora_v2.py           # full scrape
Output:
    ccaurora_courses.csv
"""

import asyncio
import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "https://ccaurora.smartcatalogiq.com"
COURSES_URL = "https://ccaurora.smartcatalogiq.com/en/2024-2025/catalog/courses"
OUTPUT      = "ccaurora_courses.csv"
SCHOOL_NAME = "Community College of Aurora"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def fetch(url):
    try:
        resp = SESSION.get(url, timeout=20)
        return resp.text if resp.status_code == 200 else None
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return None


def get_subject_urls():
    html = fetch(COURSES_URL)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if re.match(r"^/en/2024-2025/catalog/courses/[^/]+-[^/]+$", href):
            full = BASE_URL + href
            if full not in seen:
                seen.add(full)
                name = clean(a.get_text())
                name = re.sub(r"^[A-Z]+\s*[-–]\s*", "", name)
                name = re.sub(r"\s+Courses?$", "", name, flags=re.IGNORECASE).strip()
                urls.append((name, full))
    return urls


def get_course_urls_from_subject(subject_url):
    html = fetch(subject_url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    group_urls = set()
    course_urls = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+$", href):
            group_urls.add(BASE_URL + href)
        elif re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+/[^/]+$", href):
            full = BASE_URL + href
            if full not in seen:
                seen.add(full)
                course_urls.append(full)

    for group_url in sorted(group_urls):
        html2 = fetch(group_url)
        if not html2:
            continue
        soup2 = BeautifulSoup(html2, "html.parser")
        for a in soup2.find_all("a", href=True):
            href = a["href"]
            if re.match(r"^/en/2024-2025/catalog/courses/[^/]+/\d+/[^/]+$", href):
                full = BASE_URL + href
                if full not in seen:
                    seen.add(full)
                    course_urls.append(full)
        time.sleep(0.2)

    return course_urls


async def render_course(page, url, subject_name):
    """
    Use Playwright to render a course detail page and extract content.
    Structure (confirmed via debug):
      h1: "ACC 1022 ACCOUNTING PRINCIPLES II"  (code + name in one)
      #main: course description paragraphs
      h3 "Prerequisite": prereq content follows
    """
    try:
        await page.goto(url, wait_until="networkidle", timeout=20000)
        await asyncio.sleep(0.8)

        # --- Code + Name from h1 ---
        h1_text = await page.evaluate("() => { const h = document.querySelector('h1'); return h ? h.innerText : ''; }")
        h1_text = clean(h1_text)
        if not h1_text:
            return None

        # Format: "ACC 1022 ACCOUNTING PRINCIPLES II"
        m = re.match(r"^([A-Z]{2,5})\s+(\d{3,4}[A-Z]?)\s+(.+)$", h1_text)
        if m:
            code = f"{m.group(1)} {m.group(2)}"
            name = m.group(3).title()  # Title-case the all-caps name
        else:
            return None

        # --- Description from #main paragraphs ---
        description = await page.evaluate("""() => {
            const main = document.getElementById('main');
            if (!main) return '';
            // Collect text from p tags, excluding credit/hour lines
            const paras = main.querySelectorAll('p');
            const lines = [];
            for (const p of paras) {
                const t = p.innerText.trim();
                if (t && t.length > 20 && !/^\\d+(\\.\\d+)?\\s+(Credit|Contact|Lecture|Lab)/i.test(t)) {
                    lines.push(t);
                }
            }
            return lines.join(' ');
        }""")
        description = clean(description)

        # If no p tags, try getting all text from #main excluding h tags
        if not description:
            description = await page.evaluate("""() => {
                const main = document.getElementById('main');
                if (!main) return '';
                // Clone and remove headings
                const clone = main.cloneNode(true);
                clone.querySelectorAll('h1,h2,h3,h4,h5,h6').forEach(h => h.remove());
                const t = clone.innerText.trim();
                return t;
            }""")
            description = clean(description)
            # Remove credit/hour lines
            description = re.sub(r"\d+(\.\d+)?\s+(Credit|Contact|Lecture|Lab)\s+hours?[^\n]*", "", description, flags=re.IGNORECASE)
            description = clean(description)

        # --- Prereqs from h3 "Prerequisite" section ---
        prereqs = await page.evaluate("""() => {
            const h3s = document.querySelectorAll('h3');
            for (const h3 of h3s) {
                if (/Prerequisite/i.test(h3.innerText)) {
                    // Get the next sibling's text
                    let sib = h3.nextElementSibling;
                    const parts = [];
                    while (sib && sib.tagName !== 'H3') {
                        parts.push(sib.innerText.trim());
                        sib = sib.nextElementSibling;
                    }
                    return parts.join(' ');
                }
            }
            return '';
        }""")
        prereqs = clean(prereqs)
        # Extract course codes from prereq text
        if prereqs:
            codes = re.findall(r"\b([A-Z]{2,5}\s*\d{3,4}[A-Z]?)\b", prereqs)
            if codes:
                prereqs = ", ".join(codes)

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

    except Exception as e:
        print(f"    ERROR rendering {url}: {e}")
        return None


async def run(test_mode=False):
    print(f"Scraping {SCHOOL_NAME} (Playwright)...")
    print(f"Catalog: {COURSES_URL}\n")

    print("Getting subject list...")
    subjects = get_subject_urls()
    print(f"Found {len(subjects)} subjects\n")

    if test_mode:
        subjects = subjects[:3]
        print(f"TEST MODE — subjects: {[s[0] for s in subjects]}\n")

    all_courses = []
    seen_codes  = set()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        for i, (subject_name, subject_url) in enumerate(subjects, 1):
            print(f"[{i:3d}/{len(subjects)}] {subject_name}...", end=" ", flush=True)

            course_urls = get_course_urls_from_subject(subject_url)
            print(f"{len(course_urls)} courses", end=" ", flush=True)

            subject_count = 0
            for curl in course_urls:
                result = await render_course(page, curl, subject_name)
                if result and result["Course Code"] not in seen_codes:
                    seen_codes.add(result["Course Code"])
                    all_courses.append(result)
                    subject_count += 1
                await asyncio.sleep(0.2)

            print(f"→ {subject_count} parsed")

            if test_mode and subject_count > 0:
                for c in all_courses[-min(3, subject_count):]:
                    print(f"    {c['Course Code']:12s} | {c['Course Name'][:45]}")
                    print(f"    desc:    {c['Description'][:80]}")
                    print(f"    prereqs: {c['Prerequisites'] or '-'}")

        await browser.close()

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\nDone! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses")


if __name__ == "__main__":
    asyncio.run(run(test_mode="--test" in sys.argv))