import requests
from bs4 import BeautifulSoup
import re
import time
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BASE = "https://catalog.ttu.edu"
CATOID = "26"
NAVOID = "2326"
LIST_URL = f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}&filter[item_type]=3&filter[only_active]=1&filter[3]=1&filter[cpage]="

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
    codes = re.findall(r"\b([A-Z]{2,6}\s+\d{4})\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_course_links(max_pages=999):
    links = []
    page = 1

    dept_pattern = re.compile(r"^[A-Z]{2,6}\s+-\s+.+\((?:Undergraduate|Graduate) Courses?\)$")

    while True:
        url = LIST_URL + str(page)
        resp = SESSION.get(url, timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")

        current_dept = ""

        for td in soup.find_all("td"):
            all_anchors = td.find_all("a", href=re.compile(r"preview_course_nopop"))
            text = clean(td.get_text())

            if not all_anchors and dept_pattern.match(text):
                m = re.match(r"^[A-Z]+\s+-\s+(.+?)\s+\((?:Undergraduate|Graduate)", text)
                current_dept = clean(m.group(1)) if m else text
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

        next_btn = soup.find("a", string=re.compile(r"Next|Forward"))
        if not next_btn or page >= max_pages:
            break
        page += 1
        print(f"  Page {page}, found {len(links)} so far...")
        time.sleep(0.5)

    return links


def get_course_detail(coid):
    url = f"{BASE}/preview_course_nopop.php?catoid={CATOID}&coid={coid}"
    SESSION.headers.update({"Referer": f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"})
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    content = soup.find("td", class_="block_content")
    if not content:
        return "", ""

    h1 = None
    for tag in content.find_all("h1"):
        if re.search(r"[A-Z]{2,6}\s+\d{4}", tag.get_text()):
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
    text = re.sub(r"^\d+\s+Semester Credit Hours?\s*", "", text).strip()
    text = re.sub(r"^TCCNS:\s*\[?[A-Z0-9]+\]?\s*", "", text).strip()

    prereqs = ""
    description = ""

    prereq_match = re.split(r"[Pp]rerequisite[s]?(?:/[Cc]orequisite)?\s*:", text, maxsplit=1)
    if len(prereq_match) > 1:
        before = clean(prereq_match[0])
        after = prereq_match[1]

        prereq_sentence = re.split(r"\b(Cross-listed|Note|Offered|Credit)", after)[0]
        prereq_sentence = re.split(r"\.\s+[A-Z]", prereq_sentence)[0]
        prereqs = extract_prereq_codes(prereq_sentence)

        remainder = after[len(prereq_sentence):].lstrip(". ").strip()
        description = clean(before) if before else clean(remainder)
    else:
        description = text

    for stop in ["Cross-listed", "Offered only", "Credit not allowed", "Note:"]:
        if stop in description:
            description = description.split(stop)[0]
    description = clean(description)

    return description, prereqs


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
        {"program_id": program_id, "code": code, "name": name,
         "description": description, "prerequisites": prerequisites}
    ).execute()
    return res.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    res = supabase.table("program_courses").select("id").eq("program_id", program_id).eq("course_id", course_id).execute()
    if res.data:
        return
    supabase.table("program_courses").insert(
        {"program_id": program_id, "course_id": course_id, "position": position}
    ).execute()


# ----------------------------
# MAIN
# ----------------------------
def main():
    print("Collecting course links...")
    links = get_course_links()
    print(f"Found {len(links)} courses across all pages")

    school_id = upsert_school(
        name="Texas Tech University",
        school_type="Public University",
        catalog_url=f"{BASE}/content.php?catoid={CATOID}&navoid={NAVOID}"
    )

    all_courses = []
    program_cache = {}

    for i, (dept, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  Processing {i}/{len(links)}...")

        try:
            description, prereqs = get_course_detail(coid)

            # Cache program_id to avoid repeated DB lookups
            if dept not in program_cache:
                program_cache[dept] = upsert_program(school_id, dept)
            program_id = program_cache[dept]

            course_id = upsert_course(
                program_id=program_id,
                code=code,
                name=name,
                description=description,
                prerequisites=prereqs,
            )
            upsert_program_course(program_id, course_id, i)
            all_courses.append({"code": code, "prerequisites": prereqs})

            time.sleep(0.4)

        except Exception as e:
            print(f"  Error on {code}: {e}")
            time.sleep(1)

    print(f"\nDone. {len(all_courses)} total courses inserted.")


if __name__ == "__main__":
    main()