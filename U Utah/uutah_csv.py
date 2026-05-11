import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://class-schedule.app.utah.edu"
TERM = "1268"  # Fall 2025; Spring 2026 = "1264"
INDEX_URL = f"{BASE}/main/{TERM}/index.html"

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
    # Utah format: "ACCTG 2100", "IS 2010", "MATH 1210"
    codes = re.findall(r"\b([A-Z][A-Z0-9 ]{1,8}\s+\d{4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_subject_links():
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.select("a[href*='class_list.html?subject=']"):
        href = a.get("href", "")
        # Build full URL from relative path
        if href.startswith("http"):
            full_url = href
        elif href.startswith("/"):
            full_url = BASE + href
        else:
            full_url = f"{BASE}/main/{TERM}/{href}"
        name_text = clean(a.get_text())
        # "ACCTG - Accounting" -> name="Accounting", code="ACCTG"
        m = re.match(r"^([A-Z][A-Z0-9 ]+?)\s+-\s+(.+)$", name_text)
        if m:
            code = clean(m.group(1))
            name = clean(m.group(2))
        else:
            code = name_text
            name = name_text

        subj_param = re.search(r"subject=(.+)$", href)
        subj_code = subj_param.group(1) if subj_param else code

        if full_url not in seen:
            seen.add(full_url)
            subjects.append((name, subj_code, full_url))

    return subjects


def get_courses_for_subject(subject_name, subj_code, list_url):
    resp = SESSION.get(list_url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    seen_courses = set()
    courses = []

    # Get description links directly — they have valid section numbers
    for a in soup.select("a[href*='description.html']"):
        href = a.get("href", "")
        m = re.search(r"subj=([^&]+)&catno=(\w+)&section=(\w+)", href)
        if not m:
            continue
        subj = m.group(1)
        catno = m.group(2)
        key = f"{subj}_{catno}"
        if key in seen_courses:
            continue
        seen_courses.add(key)

        desc_url = f"{BASE}/main/{TERM}/{href}" if not href.startswith("http") else href
        try:
            desc_resp = SESSION.get(desc_url, timeout=30)
            desc_soup = BeautifulSoup(desc_resp.text, "html.parser")

            h1 = desc_soup.find("h1")
            title = clean(h1.get_text()) if h1 else f"{subj} {catno}"
            title_m = re.match(r"^([A-Z][A-Z0-9 ]+?\s+\d+[A-Z]?)\s*-\s*(.+)$", title)
            code = clean(title_m.group(1)) if title_m else f"{subj} {catno}"
            name = clean(title_m.group(2)) if title_m else title

            desc_el = desc_soup.find("h2", string=re.compile("Description"))
            description = ""
            if desc_el:
                next_el = desc_el.find_next_sibling()
                if next_el:
                    description = clean(next_el.get_text())

            prereqs = ""
            prereq_el = desc_soup.find(string=re.compile(r"[Pp]rerequisite"))
            if prereq_el:
                prereq_text = clean(prereq_el)
                prereq_text = re.split(r"[Pp]rerequisites?\s*:", prereq_text)[-1]
                prereqs = extract_prereq_codes(prereq_text, current_code=code)

            courses.append({
                "School Name": "University of Utah",
                "Type": "Public University",
                "Program Name": subject_name,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs,
            })
            time.sleep(0.3)

        except Exception as e:
            print(f"    Error fetching {subj} {catno}: {e}")
            time.sleep(1)

    return courses


def test():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    for name, code, url in subjects[:2]:
        print(f"\nScraping: {name} ({code})")
        courses = get_courses_for_subject(name, code, url)
        print(f"  {len(courses)} courses found")
        for c in courses[:3]:
            print(f"  {c['Course Code']} | {c['Course Name'][:50]} | prereqs: {c['Prerequisites']}")
            print(f"  desc: {c['Description'][:100]}")
        time.sleep(1)


def main():
    print("Fetching subject links...")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects")

    all_courses = []

    for i, (name, code, url) in enumerate(subjects):
        print(f"[{i+1}/{len(subjects)}] Scraping {name}...")
        try:
            courses = get_courses_for_subject(name, code, url)
            all_courses.extend(courses)
            print(f"  → {len(courses)} courses")
            time.sleep(0.5)
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(1)

    with open("uutah_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\nDone! Saved {len(all_courses)} courses to uutah_courses.csv")


if __name__ == "__main__":
    test()