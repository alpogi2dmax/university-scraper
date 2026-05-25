"""
University of Rhode Island — Scraper → Supabase (single pass)
Catalog: https://web.uri.edu/catalog/
System:  WordPress + Kuali CMS (static HTML, no JS needed)

Setup:
    pip install requests beautifulsoup4 supabase python-dotenv

.env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_KEY=your-service-role-key

Run:
    python3 uri_supabase.py          # full scrape + upload
    python3 uri_supabase.py --test   # first 3 depts, no DB writes
"""

import requests
from bs4 import BeautifulSoup
import re
import time
import sys
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
BASE        = "https://web.uri.edu"
SCHOOL_NAME = "University of Rhode Island"
SCHOOL_TYPE = "Public University"
CATALOG_URL = f"{BASE}/catalog/"

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
})

# ── Department map ────────────────────────────────────────────────────────────

DEPT_URLS = {
    "Africana Studies":                     (f"{BASE}/catalog/active-courses/",                                                               "AAF"),
    "Accounting":                           (f"{BASE}/business/accounting/courses/",                                                          "ACC"),
    "Anthropology":                         (f"{BASE}/soc-anth/academics/ba-anthropology/course-descriptions/",                               "APG"),
    "Art":                                  (f"{BASE}/art/academics/course-descriptions/",                                                    "ART"),
    "Astronomy":                            (f"{BASE}/physics/academics/course-descriptions/",                                                "AST"),
    "Animal and Veterinary Science":        (f"{BASE}/animalvet/courses/",                                                                    "AVS"),
    "Biochemistry":                         (f"{BASE}/biochemistry/courses/",                                                                 "BCH"),
    "Biology":                              (f"{BASE}/bio/academics/bachelor-of-arts-in-biology/course-descriptions/",                        "BIO"),
    "Biomedical Engineering":               (f"{BASE}/ecbe/academics/course-descriptions-bme/",                                               "BME"),
    "Chemical Engineering":                 (f"{BASE}/cheme/academics/course-descriptions/",                                                  "CHE"),
    "Chemistry":                            (f"{BASE}/chemistry/courses/",                                                                    "CHM"),
    "Chinese":                              (f"{BASE}/languages/chinese-courses/",                                                            "CHN"),
    "Civil and Environmental Engineering":  (f"{BASE}/cve/courses/",                                                                         "CVE"),
    "Communication Studies":               (f"{BASE}/harrington/academics/communication-studies-b-a/course-descriptions/",                   "COM"),
    "Computer Science":                     (f"{BASE}/cs/academics/course-listing/",                                                          "CSC"),
    "Dance":                                (f"{BASE}/dance/courses/",                                                                        "DAN"),
    "Economics":                            (f"{BASE}/economics/courses/",                                                                    "ECN"),
    "Electrical Engineering":               (f"{BASE}/ecbe/academics/course-descriptions/",                                                   "ELE"),
    "English":                              (f"{BASE}/english/academics/course-descriptions/",                                                "ENG"),
    "Environmental Sciences":               (f"{BASE}/env/courses/",                                                                         "ENV"),
    "Finance":                              (f"{BASE}/business/finance/courses/",                                                             "FIN"),
    "French":                               (f"{BASE}/languages/french-courses/",                                                             "FRN"),
    "Food Science and Nutrition":           (f"{BASE}/fsn/courses/",                                                                         "FSN"),
    "Geology":                              (f"{BASE}/geo/academics/geology-and-geological-oceanography-b-s/curriculum/course-descriptions/", "GEO"),
    "German":                               (f"{BASE}/languages/german-courses/",                                                             "GER"),
    "Gender and Women's Studies":           (f"{BASE}/gws/courses/",                                                                         "GWS"),
    "Health Studies":                       (f"{BASE}/chs/student-resources/course-descriptions/",                                           "HPR"),
    "Human Development and Family Studies": (f"{BASE}/human-development/academics/course-descriptions/",                                     "HDF"),
    "History":                              (f"{BASE}/history/academics/b-a-history/course-descriptions/",                                   "HIS"),
    "Industrial and Systems Engineering":   (f"{BASE}/mcise/academics/course-descriptions/",                                                 "ISE"),
    "Kinesiology":                          (f"{BASE}/chs/student-resources/course-descriptions/",                                           "KIN"),
    "Library and Information Studies":      (f"{BASE}/online/programs/graduate/master-of-library-and-information-studies/curriculum/course-descriptions/", "LSC"),
    "Marine Affairs":                       (f"{BASE}/maf/academics/bachelor-of-science/course-descriptions/",                               "MAF"),
    "Marine Biology":                       (f"{BASE}/bio/marine-courses/",                                                                  "MAR"),
    "Mechanical Engineering":               (f"{BASE}/mcise/academics/course-descriptions/",                                                 "MCE"),
    "Management":                           (f"{BASE}/business/management/courses/",                                                         "MGT"),
    "Marketing":                            (f"{BASE}/business/marketing/courses/",                                                          "MKT"),
    "Mathematics":                          ("https://www.math.uri.edu/student-resources/course-descriptions/",                              "MTH"),
    "Music":                                (f"{BASE}/music/courses/",                                                                       "MUS"),
    "Natural Resources Science":            (f"{BASE}/nrs/courses/",                                                                         "NRS"),
    "Nursing":                              (f"{BASE}/nursing/courses/",                                                                     "NUR"),
    "Oceanography":                         (f"{BASE}/gso/academics/oceanography/",                                                         "OCG"),
    "Philosophy":                           (f"{BASE}/philosophy/academics/course-descriptions/",                                            "PHL"),
    "Physics":                              (f"{BASE}/physics/academics/course-descriptions/",                                               "PHY"),
    "Political Science":                    (f"{BASE}/politicalscience/academics/course-descriptions/",                                      "PSC"),
    "Psychology":                           (f"{BASE}/psychology/academics/course-descriptions/",                                            "PSY"),
    "Sociology":                            (f"{BASE}/soc-anth/academics/b-a-sociology/course-descriptions-soc/",                            "SOC"),
    "Spanish":                              (f"{BASE}/languages/spanish-courses/",                                                           "SPA"),
    "Statistics":                           (f"{BASE}/cs/academics/course-listing/",                                                         "STA"),
    "Social Work":                          (f"{BASE}/socialwork/courses/",                                                                  "SWK"),
    "Theatre":                              (f"{BASE}/theatre/academics/course-descriptions/",                                               "THE"),
    "Writing and Rhetoric":                 (f"{BASE}/harrington/academics/writing-b-a/course-descriptions/",                               "WRT"),
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean(text):
    if not text:
        return ""
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3}[A-Z]?)\b", text)
    for m in re.finditer(r"\b([A-Z]{2,6})(\d{3}[A-Z]?)\b", text):
        codes.append(f"{m.group(1)} {m.group(2)}")
    seen, result = set(), []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_desc_prereq(raw, course_code):
    raw = re.sub(r"^\([\d\-]+ crs?\.?\)\s*", "", raw).strip()
    prereqs     = ""
    description = raw
    pre_split   = re.split(r"\bPre(?:requisite)?s?\s*:", raw, maxsplit=1)
    if len(pre_split) > 1:
        description     = clean(pre_split[0])
        prereq_sentence = re.split(r"\.\s+[A-Z]", pre_split[1])[0]
        prereqs         = extract_prereq_codes(prereq_sentence, current_code=course_code)
    for stop in ["(Lec.", "(Lab.", "(Seminar)", "S/U only",
                 "May be repeated", "Not open to", "Cross-listed", "(Online)"]:
        if stop in description:
            description = description.split(stop)[0]
    return clean(description), prereqs


# ── Scrapers ──────────────────────────────────────────────────────────────────

def scrape_dept(dept_name, url, subject_prefix):
    try:
        resp = SESSION.get(url, timeout=20)
        if resp.status_code != 200:
            print(f"  HTTP {resp.status_code} — skipping")
            return []
    except Exception as e:
        print(f"  ERROR: {e}")
        return []

    soup   = BeautifulSoup(resp.text, "html.parser")
    blocks = soup.find_all("div", class_="uri-kuali-course")

    if not blocks:
        return scrape_plain_html(soup, dept_name, subject_prefix)

    courses = []
    for block in blocks:
        code_tag = block.find("span", class_="uri-kuali-course-code")
        if not code_tag:
            continue
        course_code = clean(code_tag.get_text())
        if subject_prefix and not course_code.startswith(subject_prefix):
            continue
        name_tag    = block.find("h3", class_="uri-kuali-course-title")
        course_name = clean(name_tag.get_text()) if name_tag else ""
        desc_tag    = block.find("p", class_="uri-kuali-course-description")
        raw         = clean(desc_tag.get_text()) if desc_tag else ""
        description, prereqs = parse_desc_prereq(raw, course_code)
        courses.append({
            "code": course_code, "name": course_name,
            "description": description, "prerequisites": prereqs,
            "url": url,
        })
    return courses


def scrape_plain_html(soup, dept_name, subject_prefix):
    courses = []

    # Layout A: HTML table
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue
        headers = [clean(th.get_text()).lower() for th in rows[0].find_all(["th", "td"])]
        if not any("course" in h or "title" in h for h in headers):
            continue
        try:
            code_idx  = next(i for i, h in enumerate(headers) if "course" in h)
            title_idx = next(i for i, h in enumerate(headers) if "title" in h)
            desc_idx  = next(i for i, h in enumerate(headers) if "desc" in h)
        except StopIteration:
            continue
        for row in rows[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) <= max(code_idx, title_idx, desc_idx):
                continue
            course_code = clean(cells[code_idx].get_text())
            if not course_code or not re.match(r"^[A-Z]{2,6}\s+\d{3}", course_code):
                continue
            if subject_prefix and not course_code.startswith(subject_prefix):
                continue
            course_name = clean(cells[title_idx].get_text())
            raw         = clean(cells[desc_idx].get_text())
            description, prereqs = parse_desc_prereq(raw, course_code)
            courses.append({
                "code": course_code, "name": course_name,
                "description": description, "prerequisites": prereqs,
                "url": "",
            })
        if courses:
            return courses

    # Layout B: sequential p → h3 → p
    content = soup.find("div", class_="entry-content") or soup.find("main")
    if not content:
        return courses

    code_re  = re.compile(r"^([A-Z]{2,6}\s+\d{3}[A-Z]?[A-Z]?)\s*$")
    elements = [el for el in content.descendants
                if getattr(el, "name", None) in ("p", "h3", "h2")]
    i = 0
    while i < len(elements):
        el   = elements[i]
        text = clean(el.get_text())
        m    = code_re.match(text) if el.name == "p" else None
        if m:
            course_code = m.group(1)
            if subject_prefix and not course_code.startswith(subject_prefix):
                i += 1
                continue
            course_name, raw = "", ""
            if i+1 < len(elements) and elements[i+1].name == "h3":
                course_name = clean(elements[i+1].get_text())
                if i+2 < len(elements) and elements[i+2].name == "p":
                    raw = clean(elements[i+2].get_text())
                    i += 3
                else:
                    i += 2
            else:
                i += 1
            description, prereqs = parse_desc_prereq(raw, course_code)
            courses.append({
                "code": course_code, "name": course_name,
                "description": description, "prerequisites": prereqs,
                "url": "",
            })
            continue
        i += 1
    return courses


# ── Supabase helpers (select-first pattern) ───────────────────────────────────

def upsert_school():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": SCHOOL_NAME, "type": SCHOOL_TYPE, "catalog_url": CATALOG_URL}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name, url):
    res = (
        supabase.table("programs")
        .select("id")
        .eq("school_id", school_id)
        .eq("name", name)
        .execute()
    )
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": "", "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, course):
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", course["code"])
        .execute()
    )
    if res.data:
        return
    supabase.table("courses").insert({
        "program_id":    program_id,
        "code":          course["code"],
        "name":          course["name"],
        "description":   course["description"],
        "prerequisites": course["prerequisites"],
        "url":           course["url"],
    }).execute()


# ── Test mode (no DB writes) ──────────────────────────────────────────────────

def test():
    sample = list(DEPT_URLS.items())[:3]
    for dept_name, (url, prefix) in sample:
        print(f"\n=== {dept_name} ({prefix}) ===")
        courses = scrape_dept(dept_name, url, prefix)
        print(f"  {len(courses)} courses")
        for c in courses[:4]:
            print(f"  {c['code']:12s} | {c['name'][:40]:40s}")
            print(f"               desc:    {c['description'][:80]}")
            print(f"               prereqs: {c['prerequisites'] or '-'}")
        time.sleep(0.5)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}\n")

    program_cache = {}
    total_courses = 0
    n = len(DEPT_URLS)

    for i, (dept_name, (url, prefix)) in enumerate(DEPT_URLS.items(), 1):
        print(f"[{i:2d}/{n}] {dept_name}...", end=" ", flush=True)
        try:
            courses = scrape_dept(dept_name, url, prefix)
            if not courses:
                print("0 courses, skipping")
                time.sleep(0.3)
                continue

            if dept_name not in program_cache:
                program_cache[dept_name] = upsert_program(school_id, dept_name, url)
            program_id = program_cache[dept_name]

            for course in courses:
                upsert_course(program_id, course)
                total_courses += 1

            print(f"{len(courses)} courses upserted")
            time.sleep(0.4)

        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        main()