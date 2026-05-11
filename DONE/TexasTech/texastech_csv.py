import requests
from bs4 import BeautifulSoup
import csv
import re
import time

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


SKIP_TERMS = {
    "university", "texas", "tech", "catalog", "search", "filter",
    "page", "portfolio", "help", "select", "global", "course",
    "mission", "administration", "registration", "admission",
    "grading", "graduation", "scholarship", "tuition", "faculty",
    "primarily", "graduate", "freshmen", "sophomores", "juniors",
    "seniors", "choose", "keyword", "click", "view", "developmental",
    "raiderlink", "directory", "type",
}


def is_dept_name(text):
    if not text or len(text) > 80:
        return False
    if not re.match(r"^[A-Z][a-zA-Z\s,&/\-]+$", text):
        return False
    lower = text.lower()
    if any(term in lower for term in SKIP_TERMS):
        return False
    if len(text.split()) == 1 and len(text) < 4:
        return False
    return True


def get_course_links(max_pages=999):
    links = []
    page = 1

    # TTU dept pattern: "AAEC - Agricultural and Applied Economics (Undergraduate Courses)"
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
                # Extract just the dept name without code and level
                # "AAEC - Agricultural and Applied Economics (Undergraduate Courses)"
                # -> "Agricultural and Applied Economics"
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

    print(f"  FULL TEXT: {text[:300]}")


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


def test():
    print("Collecting course links (pages 1-2)...")
    links = get_course_links(max_pages=2)
    print(f"Found {len(links)} courses")

    for dept, code, name, coid in links[80:83]:
        print(f"\nFetching: {code} - {name} (coid={coid})")
        description, prereqs = get_course_detail(coid)
        print(f"  Dept: {dept}")
        print(f"  Description: {description[:100]}...")
        print(f"  Prerequisites: {prereqs}")
        time.sleep(0.4)


def main():
    print("Collecting course links...")
    links = get_course_links()
    print(f"Found {len(links)} courses across all pages")

    all_courses = []

    for i, (dept, code, name, coid) in enumerate(links):
        if i % 50 == 0:
            print(f"  Fetching details {i}/{len(links)}...")
        try:
            description, prereqs = get_course_detail(coid)
            all_courses.append({
                "School Name": "Texas Tech University",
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
            print(f"  Error on {code}: {e}")
            time.sleep(1)

    with open("ttu_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to ttu_courses.csv")


if __name__ == "__main__":
    main()