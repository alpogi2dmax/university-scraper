"""
College of Southern Nevada — Course Scraper → CSV
Catalog: https://catalog.csn.edu/
System:  Acalog, catoid=19, navoid=6603
WAF:     AWS WAF — Playwright required for ALL pages

Run:
    python3 scrape_csn.py --test    # 2 pages only
    python3 scrape_csn.py           # full scrape (~2,794 courses, 28 pages)
Output:
    csn_courses.csv
"""

import asyncio, csv, re, sys, time
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL    = "https://catalog.csn.edu"
CATOID      = "19"
NAVOID      = "6603"
OUTPUT      = "csn_courses.csv"
SCHOOL_NAME = "College of Southern Nevada"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.csn.edu/"

FIELDNAMES  = ["School Name","Type","Program Name","Credential",
               "Course Code","Course Name","Description","Prerequisites"]


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()

def extract_prereqs(text):
    if not text: return ""
    m = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        pre = re.split(r"\b(Corequisite|Note:|Credit|This course|Co-?req)",
                       m[1], maxsplit=1, flags=re.IGNORECASE)[0].split(".")[0].strip()
        codes = re.findall(r"\b([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\b", pre)
        return ", ".join(clean(c) for c in codes) if codes else ""
    return ""

def listing_url(pg):
    return (f"{BASE_URL}/content.php?catoid={CATOID}&navoid={NAVOID}"
            f"&filter[item_type]=3&filter[only_active]=1&filter[3][]=1&filter[cpage]={pg}")

def parse_listing(html):
    soup = BeautifulSoup(html, "html.parser")
    entries = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "preview_course_nopop.php" in href and f"catoid={CATOID}" in href:
            mm = re.search(r"coid=(\d+)", href)
            if mm: entries.append((clean(a.get_text()), mm.group(1)))
    return entries

def parse_detail(html, listing_name=""):
    soup = BeautifulSoup(html, "html.parser")

    title_el = soup.find("h1", id="course_preview_title")
    if not title_el:
        for tag in soup.find_all(["h1","h2"]):
            if re.search(r"[A-Z]{2,6}[\s\-]\d{3}", clean(tag.get_text())):
                title_el = tag; break

    title = clean(title_el.get_text()) if title_el else ""
    mm = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\u2013\xa0]+\s*(.+)", title)
    if not mm: mm = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s+(.+)", title)
    if mm:
        code = clean(mm.group(1))
        name = clean(mm.group(2).rstrip(". "))
    else:
        mm2  = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", listing_name)
        code = clean(mm2.group(1)) if mm2 else ""
        name = clean(mm2.group(2)) if mm2 else listing_name

    code    = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2", code)
    program = re.match(r"([A-Z]+)", code).group(1) if code else "General"

    desc = prereqs = ""
    for sel in ["td.block_content", "div.block_content", "#acalog-content"]:
        block = soup.select_one(sel)
        if block:
            full = clean(block.get_text(" "))
            if len(full) < 20: continue
            # CSN: "Credits: 3 Semesters Offered: ... Description ACTUAL TEXT"
            stripped = re.sub(r"^.*?\bDescription\s*", "", full, flags=re.IGNORECASE).strip()
            if len(stripped) >= len(full.strip()) - 5:
                stripped = re.sub(r"^.*?\d+(?:\.\d+)?\s+credit(?:s|\s+hours?)?\s*",
                                  "", full, flags=re.IGNORECASE).strip()
            if len(stripped) >= len(full.strip()) - 5 and code and name:
                code_m = re.search(re.escape(code), full, flags=re.IGNORECASE)
                if code_m:
                    after = full[code_m.end():].lstrip(" -\u2013")
                    best  = 0
                    for n in range(min(len(name.split()), 6), 0, -1):
                        chunk = " ".join(name.split()[:n])
                        nm    = re.search(re.escape(chunk), after, flags=re.IGNORECASE)
                        if nm: best = nm.end(); break
                    stripped = after[best:].strip()
                    stripped = re.sub(r"^[A-Z]{1,3}\b\s+", "", stripped).strip()
            stripped = re.split(r"\s*Back to Top\b", stripped, flags=re.IGNORECASE)[0].strip()
            prereqs  = extract_prereqs(stripped)
            desc     = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", stripped,
                                maxsplit=1, flags=re.IGNORECASE)[0] if prereqs else stripped
            desc     = clean(desc)
            break

    # Last resort: text after h1
    if not desc and title_el:
        parts = []
        for sib in title_el.find_next_siblings():
            txt = clean(sib.get_text())
            if "Back to Top" in txt: break
            txt = re.sub(r"^.*?\bDescription\s*", "", txt, flags=re.IGNORECASE).strip()
            if len(txt) > 20: parts.append(txt)
        if parts:
            full     = " ".join(parts)
            prereqs  = extract_prereqs(full)
            desc     = re.split(r"\bPrerequisite(?:s|\(s\))?\s*[:\-]", full,
                                maxsplit=1, flags=re.IGNORECASE)[0] if prereqs else full
            desc     = clean(desc)

    return code, name, program, desc, prereqs


async def main():
    test_mode = "--test" in sys.argv
    print("="*60)
    print(f"School:  {SCHOOL_NAME}")
    print(f"Catalog: {CATALOG_URL}  catoid={CATOID}  navoid={NAVOID}")
    if test_mode: print("Mode:    TEST (2 pages)")
    print("="*60+"\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx     = await browser.new_context(user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"))
        page = await ctx.new_page()

        # Prime WAF
        print("Priming WAF session...")
        await page.goto(f"{BASE_URL}/index.php?catoid={CATOID}",
                        wait_until="networkidle", timeout=60000)
        await asyncio.sleep(2)

        # Step 1: Find total pages
        print("\nStep 1: Finding total pages...")
        await page.goto(listing_url(1), wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(1)
        html1  = await page.content()
        links1 = parse_listing(html1)
        print(f"  Links on page 1: {len(links1)}")
        if links1: print(f"  Sample: {links1[0][0][:60]}")

        soup1 = BeautifulSoup(html1, "html.parser")
        pgs   = []
        for a in soup1.find_all("a", href=True):
            for pat in [r"filter\[cpage\]=(\d+)", r"&cpage=(\d+)"]:
                mm = re.search(pat, a["href"])
                if mm: pgs.append(int(mm.group(1)))
        last_page = max(pgs) if pgs else 1

        if last_page == 1 and links1:
            pg = 2
            while pg <= 50:
                await page.goto(listing_url(pg), wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(0.8)
                l2 = parse_listing(await page.content())
                if len(l2) < 5: break
                last_page = pg
                print(f"  Links on page {pg}: {len(l2)}")
                pg += 1

        print(f"  Total pages: {last_page}\n")
        if test_mode: last_page = min(last_page, 2)

        # Step 2: Collect all links
        print(f"Step 2: Collecting links ({last_page} pages)...")
        all_entries, seen = [], set()
        for pg in range(1, last_page + 1):
            print(f"  Page {pg}/{last_page}...", end=" ", flush=True)
            await page.goto(listing_url(pg), wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(0.8)
            entries = parse_listing(await page.content())
            new = 0
            for nm, coid in entries:
                if coid not in seen:
                    seen.add(coid); all_entries.append((nm, coid)); new += 1
            print(f"{new} new (total {len(all_entries)})")

        if not all_entries:
            print("✗ No courses found."); await browser.close(); return

        # Step 3: Detail pages
        print(f"\nStep 3: Fetching {len(all_entries)} details...")
        rows = []
        for i, (lname, coid) in enumerate(all_entries, 1):
            print(f"  [{i:4d}/{len(all_entries)}] coid={coid:6s}", end=" ", flush=True)
            url = f"{BASE_URL}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(0.4)
                code, name, program, desc, prereqs = parse_detail(await page.content(), lname)
            except Exception as e:
                print(f"✗ {str(e)[:50]}")
                mm2  = re.match(r"([A-Z]{2,6}[\s\-]\d{3,4}[A-Z]?)\s*[\-\s]+\s*(.+)", lname)
                code = re.sub(r"([A-Z]{2,6})\-(\d{3,4})", r"\1 \2", clean(mm2.group(1))) if mm2 else ""
                name = clean(mm2.group(2)) if mm2 else lname
                program = re.match(r"([A-Z]+)", code).group(1) if code else "General"
                desc = prereqs = ""

            print(f"{code:12s} | {(desc[:28]+'...') if desc else 'no desc'}")
            rows.append({"School Name": SCHOOL_NAME, "Type": SCHOOL_TYPE,
                         "Program Name": program or "General", "Credential": "",
                         "Course Code": code, "Course Name": name or lname,
                         "Description": desc, "Prerequisites": prereqs})
            if i % 50 == 0: await asyncio.sleep(1)

        await browser.close()

    print(f"\n{'='*60}\nTotal: {len(rows)} courses")
    if rows and not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDNAMES)
            w.writeheader(); w.writerows(rows)
        print(f"Saved → {OUTPUT}")
    elif rows:
        print("\nSample:")
        for r in rows[:5]:
            print(f"\n  {r['Course Code']:12s} | {r['Program Name'][:18]:18s} | {r['Course Name'][:38]}")
            print(f"    desc:    {r['Description'][:100]}")
            print(f"    prereqs: {r['Prerequisites'] or '-'}")

if __name__ == "__main__":
    asyncio.run(main())