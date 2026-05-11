import requests
import csv
import re
import time

# OSU Content API — used by classes.osu.edu
API_BASE = "https://content.osu.edu/v2/classes/search"
TERM = "1254"   # Autumn 2025; try "1254" for Spring 2026
CAMPUS = "col"  # Columbus

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Referer": "https://classes.osu.edu/",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,8}\s+\d{4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subjects():
    """Fetch subject list from the API."""
    url = "https://content.osu.edu/v2/classes/search"
    params = {"q": "", "campus": CAMPUS, "term": TERM, "p": 1, "pageSize": 1}
    try:
        resp = SESSION.get(url, params=params, timeout=30)
        print(f"  Response: {resp.text[:800]}")
        data = resp.json()
        # Extract unique subjects from facets if available
        facets = data.get("data", {}).get("facets", {})
        subject_facet = facets.get("subject", [])
        if subject_facet:
            return [(s.get("description", s["code"]), s["code"]) for s in subject_facet]
    except Exception as e:
        print(f"Subject fetch error: {e}")
    return []

def get_courses_for_subject(subject_name, subject_code):
    courses = {}
    page = 1

    while True:
        params = {
            "q": "accounting",
            "campus": CAMPUS,
            "term": TERM,
            "p": 1,
            "pageSize": 5,
        }
        try:
            resp = SESSION.get(API_BASE, params=params, timeout=30)
            print(f"  Status: {resp.status_code}")
            print(f"  Response: {resp.text[:300]}")
            break  # just first attempt
        except Exception as e:
            print(f"  Error: {e}")
            break

    return []


# def get_courses_for_subject(subject_name, subject_code):
#     courses = {}
#     page = 1

#     while True:
#         params = {
#             "q": "",
#             "subject": subject_code,
#             "campus": CAMPUS,
#             "term": TERM,
#             "p": page,
#             "pageSize": 100,
#         }
#         try:
#             resp = SESSION.get(API_BASE, params=params, timeout=30)
#             if resp.status_code != 200:
#                 print(f"  HTTP {resp.status_code}: {resp.text[:100]}")
#                 break
#             data = resp.json()
#         except Exception as e:
#             print(f"  Error: {e}")
#             break

#         items = (data.get("data", {}) or {}).get("courses", [])
#         if not items:
#             break

#         for item in items:
#             course_id = item.get("courseId") or item.get("course", {}).get("courseId", "")
#             if course_id in courses:
#                 continue

#             course_data = item.get("course", item)
#             subj = course_data.get("subject", subject_code)
#             num = course_data.get("catalogNumber", course_data.get("courseNumber", ""))
#             code = clean(f"{subj} {num}")
#             name = clean(course_data.get("title", course_data.get("courseTitle", "")))
#             description = clean(
#                 course_data.get("description", course_data.get("courseDescription", ""))
#             )
#             prereq_raw = clean(
#                 course_data.get("prerequisiteDescription", "") or
#                 course_data.get("enrollmentRequirement", "")
#             )

#             if not prereq_raw and description:
#                 split = re.split(r"[Pp]rerequisite[s]?\s*:", description, maxsplit=1)
#                 if len(split) > 1:
#                     prereq_raw = split[1].split(".")[0]
#                     description = clean(split[0])

#             prereqs = extract_prereq_codes(prereq_raw, current_code=code)
#             courses[course_id or code] = {
#                 "code": code,
#                 "name": name,
#                 "description": description,
#                 "prerequisites": prereqs,
#                 "program": subject_name,
#             }

#         total_pages = (data.get("data", {}) or {}).get("totalPages", 1)
#         if page >= total_pages:
#             break
#         page += 1
#         time.sleep(0.2)

#     return list(courses.values())


def test():
    print("Testing OSU API...")
    # Try a few known subjects
    for name, code in [("Accounting & MIS", "ACCTMIS"), ("Math", "MATH"), ("CSE", "CSE")]:
        print(f"\nScraping: {code}")
        courses = get_courses_for_subject(name, code)
        print(f"  {len(courses)} courses found")
        for c in courses[:3]:
            print(f"  {c['code']} | {c['name'][:50]} | prereqs: {c['prerequisites']}")
        time.sleep(0.5)


def main():
    print("Fetching subjects...")
    subjects = get_subjects()
    if not subjects:
        print("Subject fetch failed, using hardcoded list...")
        subjects = [
            ("Accounting & MIS", "ACCTMIS"), ("Math", "MATH"), ("CSE", "CSE"),
            ("English", "ENGLISH"), ("Physics", "PHYSICS"), ("Chemistry", "CHEM"),
            ("Economics", "ECON"), ("Psychology", "PSYCH"), ("History", "HISTORY"),
            ("Biology", "BIOLOGY"),
        ]

    print(f"Found {len(subjects)} subjects")
    all_courses = []

    for i, (name, code) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] Scraping {name} ({code})...")
        try:
            courses = get_courses_for_subject(name, code)
            for c in courses:
                all_courses.append({
                    "School Name": "Ohio State University",
                    "Type": "Public University",
                    "Program Name": c["program"],
                    "Credential": "",
                    "Course Code": c["code"],
                    "Course Name": c["name"],
                    "Description": c["description"],
                    "Prerequisites": c["prerequisites"],
                })
            print(f"  → {len(courses)} courses")
            time.sleep(0.3)
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(1)

    with open("osu_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to osu_courses.csv")


if __name__ == "__main__":
    test()