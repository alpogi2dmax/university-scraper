import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE = "https://acalogcatalog.uwyo.edu"
CATOID = "14"
LIST_URL = f"{BASE}/content.php?catoid={CATOID}&navoid=1193&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]="

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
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
    codes = re.findall(r"\b([A-Z]{2,8}\s+\d{4})\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


SKIP_TERMS = {
    "university", "wyoming", "catalog", "search", "filter",
    "page", "portfolio", "help", "select", "global", "course",
    "advising", "mission", "administration", "registration",
    "admission", "disability", "ferpa", "grading", "graduation",
    "honor", "scholarship", "tuition", "accreditation", "armed",
    "faculty", "intercollegiate", "national", "success", "commonly",
    "primarily", "graduate", "freshmen", "sophomores", "juniors",
    "seniors", "choose", "keyword", "type", "my portfolio"
}


def is_dept_name(text):
    if not text or len(text) > 60:
        return False
    words = text.split()
    if len(words) == 1 and text not in {"Accounting", "Agriculture", "Anthropology",
                                         "Architecture", "Astronomy", "Bioengineering",
                                         "Botany", "Chemistry", "Classics", "Communication",
                                         "Economics", "Education", "English", "Entomology",
                                         "Finance", "Geography", "Geology", "German",
                                         "History", "Japanese", "Kinesiology", "Latin",
                                         "Law", "Management", "Marketing", "Mathematics",
                                         "Microbiology", "Music", "Neuroscience", "Nursing",
                                         "Philosophy", "Physics", "Psychology", "Sociology",
                                         "Statistics", "Theatre", "Zoology"}:
        return False
    if not re.match(r"^[A-Z][a-zA-Z\s,&/\-]+$", text):
        return False
    lower = text.lower()
    if any(term in lower for term in SKIP_TERMS):
        return False
    return True


def get_course_links(max_pages=57):
    links = []
    page = 1

    while True:
        url = LIST_URL + str(page)
        resp = SESSION.get(url, timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        current_dept = ""

        for td in soup.find_all("td"):
            all_anchors = td.find_all("a", href=re.compile(r"preview_course_nopop"))
            text = clean(td.get_text())

            if not all_anchors and is_dept_name(text):
                current_dept = text
                continue

            if len(all_anchors) == 1:
                a = all_anchors[0]
                coid_match = re.search(r"coid=(\d+)", a["href"])
                if not coid_match:
                    continue
                coid = coid_match.group(1)
                title = clean(a.get_text())
                m = re.match(r"([A-Z]+\s+\d+)\s+-\s+(.*)", title)
                code = clean(m.group(1)) if m else title
                name = clean(m.group(2)) if m else ""
                links.append((current_dept, code, name, coid))

        if page >= max_pages:
            break
        page += 1
        print(f"  Page {page}/{max_pages}, found {len(links)} so far...")
        time.sleep(0.5)

    return links


def get_course_detail(coid):
    url = f"{BASE}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
    SESSION.headers.update({"Referer": f"{BASE}/content.php?catoid={CATOID}&navoid=1193"})
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    content = soup.find("td", class_="block_content")
    if not content:
        return "", ""

    h1 = None
    for tag in content.find_all("h1"):
        if re.search(r"[A-Z]{2,8}\s+\d{4}", tag.get_text()):
            h1 = tag
            break

    if not h1:
        return "", ""

    text = ""
    for sibling in h1.next_siblings:
        if hasattr(sibling, "get_text"):
            text += sibling.get_text(" ") + " "
        else:
            text += str(sibling)
    text = clean(text)

    for stop in ["Back to Top", "Print-Friendly Page", "Facebook this Page"]:
        if stop in text:
            text = text.split(stop)[0]

    text = re.sub(r"^\.\s*", "", text)

    prereqs = ""
    prereq_match = re.split(r"[Pp]rerequisite[s]?(?:/[Cc]orequisite)?\s*:", text, maxsplit=1)
    if len(prereq_match) > 1:
        prereq_text = re.split(r"\b(Cross-listed|Note|Offered|Credit)", prereq_match[1])[0]
        prereqs = extract_prereq_codes(prereq_text)

    desc = prereq_match[0]
    for stop in ["Cross-listed", "Offered only", "Credit not allowed", "Note:"]:
        desc = desc.split(stop)[0]
    desc = clean(desc)

    return desc, prereqs


# ----------------------------
# SUPABASE HELPERS
# ----------------------------
def upsert_school(name, school_type, catalog_url):
    res = supabase.table("schools").select("id").eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": name, "type": school_type, "catalog_url": catalog_url}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name, credential="", url=""):
    res = supabase.table("programs").select("id").eq("school_id", school_id).eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": credential, "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, code, name, description, prerequisites):
    res = supabase.table("courses").select("id").eq("program_id", program_id).eq("code", code).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("courses").insert(
        {"program_id": program_id, "code": code, "name": name, "description": description, "prerequisites": prerequisites}
    ).execute()
    return res.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    res = supabase.table("program_courses").select("id").eq("program_id", program_id).eq("course_id", course_id).execute()
    if res.data:
        return
    supabase.table("program_courses").insert(
        {"program_id": program_id, "course_id": course_id, "position": position}
    ).execute()


def link_prerequisites():
    print("\nLinking prerequisites...")

    all_db_courses = supabase.table("courses").select("id, code, prerequisites").execute().data
    code_to_id = {row["code"]: row["id"] for row in all_db_courses}

    linked = 0
    for course in all_db_courses:
        if not course.get("prerequisites"):
            continue

        course_id = course["id"]
        prereq_codes = [c.strip() for c in course["prerequisites"].split(",")]

        for prereq_code in prereq_codes:
            prereq_id = code_to_id.get(prereq_code)
            if prereq_id and prereq_id != course_id:
                try:
                    res = supabase.table("course_prerequisites").select("id") \
                        .eq("course_id", course_id) \
                        .eq("prerequisite_course_id", prereq_id).execute()
                    if not res.data:
                        supabase.table("course_prerequisites").insert(
                            {"course_id": course_id, "prerequisite_course_id": prereq_id}
                        ).execute()
                        linked += 1
                        time.sleep(0.05)
                except Exception as e:
                    print(f"  Warning: {course['code']} -> {prereq_code}: {e}")
                    time.sleep(1)
                    continue

    print(f"  → {linked} prerequisite links created")


# ----------------------------
# MAIN
# ----------------------------
def main():
    print("Collecting course links...")
    links = get_course_links()
    print(f"Found {len(links)} courses across all pages")

    school_id = upsert_school(
        name="University of Wyoming",
        school_type="Public University",
        catalog_url=f"{BASE}/content.php?catoid={CATOID}&navoid=1193"
    )

    all_courses = []

    for i, (dept, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  Fetching course details {i}/{len(links)}...")

        try:
            description, prereqs = get_course_detail(coid)

            program_id = upsert_program(school_id, dept)

            course_id = upsert_course(
                program_id=program_id,
                code=code,
                name=name,
                description=description,
                prerequisites=prereqs
            )
            upsert_program_course(program_id, course_id, i)
            all_courses.append({"code": code, "prerequisites": prereqs})

            print(f"  → {code} upserted")
            time.sleep(0.4)

        except Exception as e:
            print(f"  Error on {code} (coid={coid}): {e}")
            time.sleep(1)

    print(f"\nDone. {len(all_courses)} total courses in database.")


if __name__ == "__main__":
    main()