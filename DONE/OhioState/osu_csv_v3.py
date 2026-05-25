"""
Ohio State University — Course Scraper → CSV  (v3)
API: content.osu.edu/v2/classes/search

Fix vs v2:
  - Subject discovery queries each letter A-Z explicitly via q= parameter
    instead of paginating all courses (which hits 503 after page 1)
  - Falls back to known subject list if API queries fail

Run:
    python3 scrape_osu_v3.py --test    # CSE + MATH only
    python3 scrape_osu_v3.py           # full scrape
Output:
    osu_courses_v3.csv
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

# Known subjects from existing DB (76 already scraped) — used as seed
KNOWN_SUBJECTS = {
    "ACADAFF": "Academic Affairs",
    "ACCAD":   "Adv Computing Cntr Arts & Design",
    "ACCTMIS": "Accounting and Management Info",
    "ACEL":    "Agricultural Comm, Ed & Ldrshp",
    "AEDECON": "Agricul Envrmntl & Devlop Econ",
    "AEROENG": "Aerospace Engineering",
    "AFAMAST": "African American & African Std",
    "AGRCOMM": "Agricultural Communication",
    "AGSYSMT": "Agricultural Systems Mgmt",
    "AIRSCI":  "Air Force Aerospace Studies",
    "AMINSTS": "American Indian Studies",
    "ANATOMY": "Anatomy",
    "ANIMSCI": "Animal Sciences",
    "ANTHROP": "Anthropology",
    "ARABIC":  "Arabic",
    "ARCH":    "Architecture",
    "ART":     "Art",
    "ARTEDUC": "Art Education",
    "ARTSSCI": "Arts and Sciences",
    "ASAMSTS": "Asian American Studies",
    "ASE":     "Agriscience Education",
    "ASL":     "American Sign Language",
    "ASTRON":  "Astronomy",
    "ATHTRNG": "Athletic Training",
    "ATMOSSC": "Atmospheric Sciences",
    "AVIATN":  "Aviation",
    "BCS":     "Bosnian/Croatian/Serbian",
    "BIOCHEM": "Biochemistry",
    "BIOETHC": "Bioethics",
    "BIOLOGY": "Biology",
    "BIOMEDE": "Biomedical Engineering",
    "BIOMSCI": "Biomedical Science",
    "BIOPHRM": "Biological Chem & Pharmacology",
    "BIOPHYS": "Biophysics",
    "BMI":     "Biomedical Informatics",
    "BSGP":    "Biomedical Sciences Grad Prog",
    "BUSADM":  "Business Administration",
    "BUSFIN":  "Business Admin : Finance",
    "BUSMHR":  "Business Admin : Mgmt & HR",
    "BUSML":   "Business Admin:Marketing & Log",
    "BUSOBA":  "Bus Admin: Operat & Bus Analyt",
    "CATALAN": "Catalan",
    "CBE":     "Chemical and Biomolecular Eng",
    "CBG":     "Cancer Biology and Genetics",
    "CHEM":    "Chemistry",
    "CHEMPHY": "Chemical Physics",
    "CHINESE": "Chinese",
    "CIVICLL": "CIVICLL",
    "CIVILEN": "Civil Engineering",
    "CLAS":    "Classics",
    "CLLC":    "Center for Lang, Lit & Culture",
    "COMLDR":  "Community Leadership",
    "COMM":    "Communication",
    "COMPEDU": "COMPEDU",
    "COMPSTD": "Comparative Studies",
    "CONSCI":  "Consumer Sciences",
    "CONSYSM": "Construction Systems Mgmt",
    "CRPLAN":  "City and Regional Planning",
    "CSCFFS":  "Consumer Sci: Con & Fam Fin Serv",
    "CSE":     "Computer Science & Engineering",
    "CSFRST":  "Consumer Sci: Fashion & Retail",
    "CSHSPMG": "Consumer Sci: Hospitality Mgt",
    "CSTW":    "Ctr for Study & Teaching Writing",
    "CYBRSEC": "CYBRSEC",
    "CZECH":   "Czech",
    "DANCE":   "Dance",
    "DENT":    "Dentistry",
    "DENTHYG": "Dental Hygiene",
    "DESIGN":  "Design",
    "DNE":     "DNE",
    "DSABLST": "Disability Studies",
    "EALL":    "East Asian Languages and Lit",
    "EARTHSC": "Earth Sciences",
    "ECE":     "Electrical and Computer Eng",
    "ECON":    "Economics",
    "EDUCST":  "Educational Studies",
}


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
            if resp.status_code == 503:
                print(f"  [503] backing off...")
                time.sleep(5 * (attempt + 1))
                continue
            print(f"  HTTP {resp.status_code}")
            return None
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep((attempt + 1) * 2)
    return None


def discover_subjects_by_letter(letter):
    """Query courses starting with a given letter to find subject codes."""
    subjects = {}
    page     = 1

    while True:
        data = api_get({
            "q":        letter,
            "campus":   CAMPUS,
            "term":     TERM,
            "p":        page,
            "pageSize": 200,
        })
        if not data:
            break

        top     = data.get("data", {})
        courses = top.get("courses", [])
        if not courses:
            break

        for item in courses:
            c    = item.get("course", {})
            code = clean(c.get("subject", ""))
            desc = clean(c.get("subjectDesc", code))
            if code and code.startswith(letter) and code not in subjects:
                subjects[code] = desc

        total_pages = int(top.get("totalPages", 1))
        if page >= total_pages:
            break
        page += 1
        time.sleep(0.3)

    return subjects


def get_all_subjects():
    """
    Discover all subjects by querying each letter A-Z.
    Start with known subjects as a base, then enrich with API queries.
    """
    subjects = dict(KNOWN_SUBJECTS)  # seed with known
    print(f"  Seeded with {len(subjects)} known subjects")

    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        try:
            found = discover_subjects_by_letter(letter)
            new   = {k: v for k, v in found.items() if k not in subjects}
            subjects.update(new)
            if new:
                print(f"  [{letter}] +{len(new)} new: {list(new.keys())}")
            else:
                print(f"  [{letter}] no new subjects")
            time.sleep(0.5)
        except Exception as e:
            print(f"  [{letter}] ERROR: {e}")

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
    for code, name in [("CSE", "Computer Science & Engineering"), ("MATH", "Mathematics")]:
        print(f"Scraping {code}...")
        courses = get_courses_for_subject(code, name)
        with_prereqs = [c for c in courses if c["Prerequisites"]]
        print(f"  {len(courses)} courses, {len(with_prereqs)} with prereqs")
        for c in courses[:3]:
            print(f"  {c['Course Code']:15s} | {c['Course Name'][:40]}")
            print(f"               desc:    {c['Description'][:80]}")
            print(f"               prereqs: {c['Prerequisites'] or '-'}")
        print()


def main():
    print("Discovering all subjects...")
    subjects = get_all_subjects()
    print(f"\nTotal: {len(subjects)} subjects\n")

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
            time.sleep(2)

    # Final dedupe across subjects
    seen, deduped = set(), []
    for row in all_courses:
        key = row["Course Code"]
        if key not in seen:
            seen.add(key)
            deduped.append(row)

    with open("osu_courses_v3.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(deduped)

    print(f"\nDone! Saved {len(deduped):,} courses to osu_courses_v3.csv")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()