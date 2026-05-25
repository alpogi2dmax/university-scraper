"""
Kellogg Community College — Course Scraper → CSV
Catalog: http://catalog.kellogg.edu/
System:  Acalog, catoid=20, navoid=985
WAF:     AWS WAF — Playwright required for ALL pages

Run:
    python3 scrape_kcc.py --test    # 2 pages only
    python3 scrape_kcc.py           # full scrape
Output:
    kcc_courses.csv
"""

import asyncio
import csv
import re
import sys
import time
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "http://catalog.kellogg.edu"
CATOID      = "20"
NAVOID      = "985"
LIST_URL    = f"{BASE_URL}/content.php"
DETAIL_BASE = f"{BASE_URL}/preview_course_nopop.php"
OUTPUT      = "kcc_courses.csv"
SCHOOL_NAME = "Kellogg Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "http://catalog.kellogg.edu/"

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
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_text = re.split(
            r"\b(Corequisite|Note:|Credit hours|This course|Co-?req)",
            m[1], maxsplit=1, flags=re.IGNORECASE
        )[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", prereq_text)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""


def get_listing_url(page_num):
    return (f"{LIST_URL}?catoid={CATOID}&navoid={NAVOID}"
            f"&filter[item_type]=3&filter[only_active]=1"
            f"&filter[3][]=1&filter[cpage]={page_num}")


def parse_listing_html(html):
    soup = BeautifulSoup(html, "html.parser")
    entries = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        if "preview_course_nopop.php" in href and f"catoid={CATOID}" in href:
            m = re.search(r"coid=(\d+)", href)
            if m:
                entries.append((clean(a.get_text()), m.group(1)))
    return entries


def parse_detail_html(html, listing_name=""):
    soup = BeautifulSoup(html, "html.parser")

    title_el = soup.find("h1", id="course_preview_title")
    if not title_el:
        for tag in soup.find_all(["h1", "h2"]):
            t = clean(tag.get_text())
            if re.search(r"[A-Z]{2,6}[\s\-]\d{3}", t):
                title_el = tag
                break

    title = clean(title_el.get_text()) if title_el else ""

    m = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
    if not m:
        m = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s+(.+)", title)
    if m:
        code = clean(m.group(1))
        name = clean(m.group(2).rstrip(". "))
    else:
        m2 = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
        code = clean(m2.group(1)) if m2 else ""
        name = clean(m2.group(2)) if m2 else listing_name

    # Normalize to space: "CET-252" → "CET 252"
    code    = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2", code)
    program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

    desc    = ""
    prereqs = ""

    for sel in ["td.block_content", "div.block_content", "#acalog-content"]:
        block = soup.select_one(sel)
        if block:
            full_text = clean(block.get_text(" "))
            if len(full_text) < 30:
                continue
            # Strip header: "HELP...Title N credit hours" or "HELP...Title N CR"
            stripped = re.sub(
                r"^.*?\d+(?:\.\d+)?\s+(?:credit\s+hours?|CR)\s*", "", full_text, flags=re.IGNORECASE
            ).strip()
            # If no credit hours, strip up to code+name
            if len(stripped) >= len(full_text.strip()) - 5 and code and name:
                name_start = " ".join(name.split()[:3])
                pat = re.escape(code) + r"\s*[-\s]*" + re.escape(name_start)
                m2 = re.search(pat, full_text, flags=re.IGNORECASE)
                if m2:
                    stripped = full_text[m2.end():].strip()
            stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
            prereqs = extract_prereqs(stripped)
            if prereqs:
                desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", stripped,
                                maxsplit=1, flags=re.IGNORECASE)[0]
                desc = clean(desc)
            else:
                desc = clean(stripped)
            break

    return code, name, program, desc, prereqs


async def main():
    test_mode = "--test" in sys.argv

    print("=" * 60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}  navoid={NAVOID}")
    if test_mode:
        print("Mode:    TEST (2 pages)")
    print("=" * 60)
    print()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # ── Boot: load catalog to pass WAF ────────────────────────────────
        print("Priming session (WAF bypass)...")
        await page.goto(f"{BASE_URL}/index.php?catoid={CATOID}",
                        wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)

        # ── Step 1: Find total pages ──────────────────────────────────────
        print("\nStep 1: Finding total pages...")
        await page.goto(get_listing_url(1), wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(1)
        html  = await page.content()
        links = parse_listing_html(html)
        print(f"  Links on page 1: {len(links)}")
        if links:
            print(f"  Sample: {links[0][0][:60]}")

        # Find pagination
        soup  = BeautifulSoup(html, "html.parser")
        pages = []
        for a in soup.find_all("a", href=True):
            for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
                m = re.search(pat, a.get("href", ""))
                if m:
                    pages.append(int(m.group(1)))
        last_page = max(pages) if pages else 1

        # Probe additional pages if only 1 found
        if last_page == 1 and links:
            pg = 2
            while pg <= 50:
                await page.goto(get_listing_url(pg),
                                wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(0.8)
                l2 = parse_listing_html(await page.content())
                if len(l2) < 5:
                    break
                last_page = pg
                print(f"  Links on page {pg}: {len(l2)}")
                pg += 1

        print(f"  Total pages: {last_page}\n")

        if test_mode:
            last_page = min(last_page, 2)

        # ── Step 2: Collect all course links ─────────────────────────────
        print(f"Step 2: Collecting course links ({last_page} pages)...")
        all_entries = []
        seen_coids  = set()

        for pg in range(1, last_page + 1):
            print(f"  Page {pg}/{last_page}...", end=" ", flush=True)
            # Always re-navigate (browser may be on a different page from probe loop)
            await page.goto(get_listing_url(pg),
                            wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(0.8)
            entries = parse_listing_html(await page.content())
            new = 0
            for name, coid in entries:
                if coid not in seen_coids:
                    seen_coids.add(coid)
                    all_entries.append((name, coid))
                    new += 1
            print(f"{new} new (total {len(all_entries)})")

        if not all_entries:
            print("✗ No courses found.")
            await browser.close()
            return

        # ── Step 3: Fetch detail pages ────────────────────────────────────
        print(f"\nStep 3: Fetching {len(all_entries)} course details...")
        rows = []

        for i, (listing_name, coid) in enumerate(all_entries, 1):
            print(f"  [{i:4d}/{len(all_entries)}] coid={coid:6s}", end=" ", flush=True)
            url = f"{DETAIL_BASE}?catoid={CATOID}&coid={coid}"
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(0.4)
                html = await page.content()
                code, name, program, desc, prereqs = parse_detail_html(html, listing_name)
            except Exception as e:
                print(f"✗ {str(e)[:50]}")
                m = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
                code    = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2",
                                 clean(m.group(1))) if m else ""
                name    = clean(m.group(2)) if m else listing_name
                program = re.match(r"([A-Z]+)", code).group(1) if code else "General"
                desc, prereqs = "", ""

            print(f"{code:12s} | {(desc[:28] + '...') if desc else 'no desc'}")
            rows.append({
                "School Name":   SCHOOL_NAME,
                "Type":          SCHOOL_TYPE,
                "Program Name":  program or "General",
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   name or listing_name,
                "Description":   desc,
                "Prerequisites": prereqs,
            })
            if i % 50 == 0:
                await asyncio.sleep(1)

        await browser.close()

    print(f"\n{'='*60}")
    print(f"Total: {len(rows)} courses")

    if rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved → {OUTPUT}")
    elif rows:
        print("\nSample:")
        for r in rows[:6]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:18]:18s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")


if __name__ == "__main__":
    asyncio.run(main())