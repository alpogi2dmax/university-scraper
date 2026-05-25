"""
Bunker Hill Community College — Course Scraper → CSV
Catalog: https://bhcc.catalog.acalog.com/
System:  Acalog, catoid=15, navoid=787
WAF:     AWS WAF with JS challenge — Playwright required for detail pages

Run:
    python3 scrape_bhcc.py --test    # 2 pages only
    python3 scrape_bhcc.py           # full scrape (~821 courses)
Output:
    bhcc_courses.csv
"""

import asyncio
import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "https://bhcc.catalog.acalog.com"
CATOID      = "15"
NAVOID      = "787"
LIST_URL    = f"{BASE_URL}/content.php"
DETAIL_BASE = f"{BASE_URL}/preview_course_nopop.php"
OUTPUT      = "bhcc_courses.csv"
SCHOOL_NAME = "Bunker Hill Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://bhcc.catalog.acalog.com/"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
})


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


def get_pages():
    params = {
        "catoid": CATOID, "navoid": NAVOID,
        "filter[item_type]": "3", "filter[only_active]": "1",
        "filter[3][]": "1", "filter[cpage]": "1",
    }
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    links = soup.find_all("a", href=lambda h: h and "preview_course_nopop" in h)
    print(f"  Links on page 1: {len(links)}")
    if links:
        print(f"  Sample: {links[0].get_text()[:60]}")

    pages = []
    for a in soup.find_all("a", href=True):
        for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
            m = re.search(pat, a.get("href", ""))
            if m:
                pages.append(int(m.group(1)))
    last = max(pages) if pages else 1

    if last == 1:
        pg = 2
        while pg <= 50:
            r2 = SESSION.get(LIST_URL, params={**params, "filter[cpage]": str(pg)}, timeout=20)
            l2 = BeautifulSoup(r2.text, "html.parser").find_all(
                "a", href=lambda h: h and "preview_course_nopop" in h
            )
            if len(l2) < 5:
                break
            last = pg
            print(f"  Links on page {pg}: {len(l2)}")
            pg += 1
            time.sleep(0.3)
    return last


def get_course_links(page_num):
    params = {
        "catoid": CATOID, "navoid": NAVOID,
        "filter[item_type]": "3", "filter[only_active]": "1",
        "filter[3][]": "1", "filter[cpage]": str(page_num),
    }
    r    = SESSION.get(LIST_URL, params=params, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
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

    # Title
    title_el = soup.find("h1", id="course_preview_title")
    if not title_el:
        for tag in soup.find_all(["h1", "h2"]):
            t = clean(tag.get_text())
            if re.search(r"[A-Z]{2,6}[\s\-]\d{3}", t):
                title_el = tag
                break

    title = clean(title_el.get_text()) if title_el else ""

    # Parse code and name: "ACC-101 - Principles of Accounting I"
    m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
    if not m:
        m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s+(.+)", title)
    if m:
        code = clean(m.group(1))
        name = clean(m.group(2).rstrip(". "))
    else:
        m2 = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
        code = clean(m2.group(1)) if m2 else ""
        name = clean(m2.group(2)) if m2 else listing_name

    # Keep BHCC hyphen format: "ACC-101"
    program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

    desc    = ""
    prereqs = ""
    block   = soup.select_one("td.block_content")
    if block and code and name:
        full_text = clean(block.get_text(" "))
        # BHCC: "HELP Catalog... Print-Friendly... CODE Name DESCRIPTION Back to Top"
        # Strip up to credit hours if present
        stripped = re.sub(
            r"^.*?\d+\s+credit\s+hours?\s*", "", full_text, flags=re.IGNORECASE
        ).strip()
        # If no credit hours, find "CODE Name" and take everything after
        if len(stripped) >= len(full_text.strip()) - 5:
            # Try full name first, then progressively shorter substrings
            name_words = name.split()
            found = False
            for n_words in range(len(name_words), 0, -1):
                name_chunk = " ".join(name_words[:n_words])
                pat = re.escape(code) + r"[^A-Za-z0-9]*" + re.escape(name_chunk)
                m2 = re.search(pat, full_text, flags=re.IGNORECASE)
                if m2:
                    remainder = full_text[m2.end():].strip()
                    # If there are leftover name words, skip them
                    remaining_words = name_words[n_words:]
                    for rw in remaining_words:
                        if remainder.lower().startswith(rw.lower()):
                            remainder = remainder[len(rw):].strip()
                    # Clean any leading non-sentence fragment:
                    # keep stripping leading words until we hit a sentence start
                    # (a word followed by lowercase letters, or "This/A/An/The")
                    while remainder:
                        # If it starts with a proper sentence indicator, stop
                        if re.match(r"(This|A |An |The |In |Students|Through|There|After|As |For |By )", remainder):
                            break
                        # If the first word is followed by a capital that starts a sentence, strip it
                        m3 = re.match(r"^(\S+)\s+([A-Z])", remainder)
                        if m3:
                            next_word = m3.group(2)
                            # Only strip if first token looks like a name fragment (no period)
                            first_token = m3.group(1)
                            if "." not in first_token and len(first_token) < 30:
                                remainder = remainder[m3.start(2):].strip()
                                continue
                        break
                    stripped = remainder
                    found = True
                    break
            if not found:
                stripped = full_text

        stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
        prereqs = extract_prereqs(stripped)
        if prereqs:
            desc = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", stripped,
                            maxsplit=1, flags=re.IGNORECASE)[0]
            desc = clean(desc)
        else:
            desc = clean(stripped)

    return code, name, program, desc, prereqs


async def scrape_details(entries):
    rows = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        print("  Loading catalog to pass WAF...")
        await page.goto(f"{BASE_URL}/index.php?catoid={CATOID}", wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)

        for i, (listing_name, coid) in enumerate(entries, 1):
            print(f"  [{i:4d}/{len(entries)}] coid={coid:6s}", end=" ", flush=True)
            url = f"{DETAIL_BASE}?catoid={CATOID}&coid={coid}"
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(0.4)
                html = await page.content()
                code, name, program, desc, prereqs = parse_detail_html(html, listing_name)
            except Exception as e:
                print(f"✗ {str(e)[:40]}")
                m = re.match(r"([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
                code    = clean(m.group(1)) if m else ""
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
    return rows


async def main():
    test_mode = "--test" in sys.argv

    print("=" * 60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}  navoid={NAVOID}")
    if test_mode:
        print("Mode:    TEST (2 pages)")
    print("=" * 60)
    print()

    print("Step 1: Finding total pages...")
    last_page = get_pages()
    print(f"  Total pages: {last_page}\n")

    if test_mode:
        last_page = min(last_page, 2)

    print(f"Step 2: Collecting course links ({last_page} pages)...")
    all_entries = []
    seen_coids  = set()
    for pg in range(1, last_page + 1):
        print(f"  Page {pg}/{last_page}...", end=" ", flush=True)
        entries = get_course_links(pg)
        new = 0
        for name, coid in entries:
            if coid not in seen_coids:
                seen_coids.add(coid)
                all_entries.append((name, coid))
                new += 1
        print(f"{new} new (total {len(all_entries)})")
        time.sleep(0.4)

    if not all_entries:
        print("✗ No courses found.")
        return

    print(f"\nStep 3: Fetching {len(all_entries)} details via Playwright (WAF bypass)...")
    rows = await scrape_details(all_entries)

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