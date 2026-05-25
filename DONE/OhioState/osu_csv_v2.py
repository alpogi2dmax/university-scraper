"""
Ohio State University — Course Scraper → CSV  (v2)
API: content.osu.edu/v2/classes/search

Fix vs v1:
  - get_all_subjects() now paginates until NO NEW subjects appear
    (v1 stopped at totalPages which was based on course count, not subjects)
  - Keeps all other logic identical

Run:
    python3 scrape_osu_v2.py --test    # CSE + MATH only
    python3 scrape_osu_v2.py           # full scrape
Output:
    osu_courses_v2.csv
"""

import requests
import csv
import re
import time
import sys

API_BASE = "https://content.osu.edu/v2/classes/search"
TERM     = "1262"   # Spring 2026
CAMPUS   = "col"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept":     "application/json",
    "Referer":    "https://classes.osu.edu/",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def api_get(params, retries=3):
    for attempt in range(retries):
        try:
            resp = SESSION.get(API_BASE, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            print(f"  HTTP {resp.status_code}")
            return None
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep((attempt + 1) * 2)
    return None


def get_all_subjects():
    """
    Paginate ALL courses sorted by subject, collecting unique subject codes.
    Stop only when a page returns no new subjects AND we've passed totalPages.
    v1 bug: stopped at totalPages which was wrong — totalPages changes per query.
    v2 fix: keep going until two consecutive pages add no new subjects.
    """
    subjects     = {}   # code -> description
    page         = 1
    no_new_streak = 0

    while True:
        data = api_get({
            "q": "", "campus": CAMPUS, "term": TERM,
            "p": page, "pageSize": 200, "sort": "subject"
        })
        if not data:
            break

        top     = data.get("data", {})
        courses = top.get("courses", [])
        if not courses:
            break

        new_this_page = 0
        for item in courses:
            c    = item.get("course", {})
            code = clean(c.get("subject", ""))
            desc = clean(c.get("subjectDesc", code))
            if code and code not in subjects:
                subjects[code] = desc
                new_this_page += 1

        total_pages = int(top.get("totalPages", 1))
        print(f"  Page {page}/{total_pages} — {len(subjects)} subjects (+{new_this_page} new)", end="\r")

        if new_this_page == 0:
            no_new_streak += 1
        else:
            no_new_streak = 0

        # Stop if: past totalPages AND no new subjects for 2 pages
        if page >= total_pages and no_new_streak >= 2:
            break
        # Safety: also stop if way past totalPages
        if page > total_pages + 10:
            break

        page += 1
        time.sleep(0.2)

    print()
    return subjects


def get_courses_for_subject(subject_code, subject_name):
    """Fetch all unique courses for a subject, deduped by courseId."""
    seen_ids = set()
    courses  = []
    page     = 1

    while True:
        data = api_get({
            "q":        "",
            "subject":  subject_code.lower(),
            "campus":   CAMPUS,
            "term":     TERM,
            "p":        page,
            "pageSize": 200,
        })
        if not data:
            break

        top   = data.get("data", {})
        items = top.get("courses", [])
        if not items:
            break

        for item in items:
            c   = item.get("course", {})
            cid = c.get("courseId", "")
            if cid and cid in seen_ids:
                continue
            if cid:
                seen_ids.add(cid)

            subj = clean(c.get("subject", subject_code))
            num  = clean(c.get("catalogNumber", ""))
            code = f"{subj} {num}".strip()
            if not code or not num:
                continue

            name        = clean(c.get("title", c.get("shortDescription", "")))
            description = clean(c.get("description", ""))

            prereqs = ""
            if description:
                m = re.split(r"\bPrereq(?:uisite)?s?\s*:", description,
                             maxsplit=1, flags=re.IGNORECASE)
                if len(m) > 1:
                    prereq_raw = m[1]
                    prereq_raw = re.split(
                        r"\.\s+[A-Z]|\bRepeatable\b|\bNot open\b|\bConcur\b",
                        prereq_raw
                    )[0]

                    full_codes = re.findall(r"\b([A-Z]{2,10}\s+\d{4}[A-Z0-9]*)\b", prereq_raw)
                    bare_nums  = re.findall(r"(?<![A-Z])\b(\d{4}[A-Z0-9]*(?:\.\d+[A-Z]*)?)\b", prereq_raw)
                    bare_codes = [f"{subj} {n}" for n in bare_nums]

                    seen_c, result = set(), []
                    for pc in [clean(x) for x in full_codes + bare_codes]:
                        if pc and pc != code and pc not in seen_c:
                            seen_c.add(pc)
                            result.append(pc)
                    prereqs = ", ".join(result)
                    description = clean(m[0])

            courses.append({
                "School Name":   "Ohio State University",
                "Type":          "Public University",
                "Program Name":  subject_name,
                "Credential":    "",
                "Course Code":   code,
                "Course Name":   name,
                "Description":   description,
                "Prerequisites": prereqs,
            })

        total_pages = int(top.get("totalPages", 1))
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.15)

    return courses


def test():
    print("Testing with CSE and MATH...\n")
    for code, name in [("CSE", "Computer Sci & Engineering"), ("MATH", "Mathematics")]:
        print(f"Scraping {code}...")
        courses = get_courses_for_subject(code, name)
        with_prereqs = [c for c in courses if c["Prerequisites"]]
        print(f"  {len(courses)} courses, {len(with_prereqs)} with prereqs")
        for c in courses[:3]:
            print(f"  {c['Course Code']:15s} | {c['Course Name'][:40]:40s}")
            print(f"               desc:    {c['Description'][:80]}")
            print(f"               prereqs: {c['Prerequisites'] or '-'}")
        print()
        time.sleep(0.5)


def main():
    print("Discovering all subjects...")
    subjects = get_all_subjects()
    print(f"Found {len(subjects)} subjects\n")

    if not subjects:
        print("ERROR: No subjects found.")
        return

    all_courses = []

    for i, (code, name) in enumerate(sorted(subjects.items()), 1):
        print(f"[{i:3d}/{len(subjects)}] {code} ({name})...", end=" ", flush=True)
        try:
            courses = get_courses_for_subject(code, name)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
            time.sleep(0.3)
        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(1)

    # Final dedupe across subjects
    seen, deduped = set(), []
    for row in all_courses:
        key = row["Course Code"]
        if key not in seen:
            seen.add(key)
            deduped.append(row)

    with open("osu_courses_v2.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(deduped)

    print(f"\nDone! Saved {len(deduped):,} courses to osu_courses_v2.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()