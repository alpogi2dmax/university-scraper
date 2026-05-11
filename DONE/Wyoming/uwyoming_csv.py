import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://acalogcatalog.uwyo.edu"
CATOID = "14"  # 2024-2025 catalog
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
    # Must be at least 2 words OR a known single-word dept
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

    # Find the h1 that contains the course code (e.g. "ACCT 2010")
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

def warm_session():
    """Hit the list page first to establish session cookies."""
    SESSION.headers.update({"Referer": f"{BASE}/content.php?catoid={CATOID}&navoid=1193"})
    SESSION.get(f"{BASE}/content.php?catoid={CATOID}&navoid=1193", timeout=30)
    time.sleep(1)

def test():
    warm_session()
    print("Collecting course links (pages 1-2)...")
    links = get_course_links(max_pages=2)
    print(f"Found {len(links)} courses")

    for dept, code, name, coid in links[:3]:
        print(f"\nFetching: {code} - {name} (coid={coid})")
        description, prereqs = get_course_detail(coid)
        print(f"  Dept: {dept}")
        print(f"  Description: {description[:100]}...")
        print(f"  Prerequisites: {prereqs}")
        time.sleep(0.4)


def main():
    warm_session()
    print("Collecting course links...")
    links = get_course_links()
    print(f"Found {len(links)} courses across all pages")

    all_courses = []

    for i, (dept, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  Fetching course details {i}/{len(links)}...")

        try:
            description, prereqs = get_course_detail(coid)
            all_courses.append({
                "School Name": "University of Wyoming",
                "Type": "Public University",
                "Program Name": dept,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs,
            })
            time.sleep(0.4)
        except Exception as e:
            print(f"  Error on {code} (coid={coid}): {e}")
            time.sleep(1)

    with open("uwyo_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uwyo_courses.csv")



if __name__ == "__main__":
    test()