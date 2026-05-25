"""
Ohio State University — Course Scraper → CSV
API: content.osu.edu/v2/classes/search

Key findings from API debug:
- Term 1262 = Spring 2026 (active)
- Course data nested under item["course"]
- Fields: subject, catalogNumber, title, description, subjectDesc
- Prerequisites inline in description after "Prereq:" label
- Subject filter only shows 10 at a time — get all via sort=subject pagination
- Dedupe by courseId (many sections per course)

Run:
    python3 scrape_osu.py --test    # CSE + MATH only
    python3 scrape_osu.py           # full scrape
Output:
    osu_courses.csv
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


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    # OSU format: "MATH 1151", "CSE 2221", "PUBHLTH 3180E"
    codes = re.findall(r"\b([A-Z]{2,10}\s+\d{4}[A-Z0-9]*)\b", text)
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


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
    The subject filter only shows 10 items per request.
    Get all subjects by paginating sort=subject and collecting unique subject codes.
    """
    subjects = {}  # code -> description
    page = 1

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

        for item in courses:
            c = item.get("course", {})
            code = clean(c.get("subject", ""))
            desc = clean(c.get("subjectDesc", code))
            if code and code not in subjects:
                subjects[code] = desc

        total_pages = int(top.get("totalPages", 1))
        print(f"  Page {page}/{total_pages} — {len(subjects)} subjects so far", end="\r")
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.2)

    print()
    return subjects  # {code: description}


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
            c       = item.get("course", {})
            cid     = c.get("courseId", "")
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

            # OSU puts prereqs inline: "...Prereq: CSE 2221 and MATH 2153..."
            # Replace the prereq extraction block with this:
            prereqs = ""
            if description:
                m = re.split(r"\bPrereq(?:uisite)?s?\s*:", description, maxsplit=1, flags=re.IGNORECASE)
                if len(m) > 1:
                    prereq_raw  = m[1]
                    prereq_raw  = re.split(r"\.\s+[A-Z]|\bRepeatable\b|\bNot open\b|\bConcur\b", prereq_raw)[0]

                    # Extract full codes like "CSE 2221" or "MATH 1151"
                    full_codes = re.findall(r"\b([A-Z]{2,10}\s+\d{4}[A-Z0-9]*)\b", prereq_raw)

                    # Extract bare numbers like "1212, 1221" — prepend current subject
                    bare_nums  = re.findall(r"(?<![A-Z])\b(\d{4}[A-Z0-9]*(?:\.\d+[A-Z]*)?)\b", prereq_raw)
                    bare_codes = [f"{subj} {n}" for n in bare_nums]

                    seen, result = set(), []
                    for c in [clean(x) for x in full_codes + bare_codes]:
                        if c and c != code and c not in seen:
                            seen.add(c)
                            result.append(c)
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
    for code, name in [("CSE", "Computer Science & Engineering"), ("MATH", "Mathematics")]:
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

    # Final dedupe across subjects (same course may appear under multiple subjects)
    seen, deduped = set(), []
    for row in all_courses:
        key = row["Course Code"]
        if key not in seen:
            seen.add(key)
            deduped.append(row)

    with open("osu_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(deduped)

    print(f"\nDone! Saved {len(deduped):,} courses to osu_courses.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()