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
    codes = re.findall(r"\b([A-Z][A-Z0-9]{1,7}\s+\d{4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def get_card(soup, header_text):
    """Return the card-body of the card whose card-header matches header_text."""
    for card in soup.select("div.card"):
        header = card.select_one("div.card-header")
        if header and clean(header.get_text()) == header_text:
            return card.select_one("div.card-body")
    return None


def get_subject_links():
    resp = SESSION.get(INDEX_URL, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects = []
    seen = set()

    for a in soup.select("a[href*='class_list.html?subject=']"):
        href = a.get("href", "")
        if href.startswith("http"):
            full_url = href
        elif href.startswith("/"):
            full_url = BASE + href
        else:
            full_url = f"{BASE}/main/{TERM}/{href}"

        name_text = clean(a.get_text())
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

            # --- Course code and name ---
            h1 = desc_soup.find("h1")
            title = clean(h1.get_text()) if h1 else f"{subj} {catno}"
            title_m = re.match(r"^([A-Z][A-Z0-9 ]+?\s+\d+[A-Z]?)\s*-\s*(.+)$", title)
            if title_m:
                code = clean(title_m.group(1))
                name = clean(title_m.group(2))
            else:
                code = f"{subj} {catno}"
                name = title

            # --- Description ---
            # div.card > div.card-header("Description") + div.card-body > div.col
            description = ""
            desc_body = get_card(desc_soup, "Description")
            if desc_body:
                col = desc_body.select_one("div.col")
                description = clean(col.get_text()) if col else clean(desc_body.get_text())

            # --- Prerequisites ---
            # div.card > div.card-header("Enrollment Information") + div.card-body
            # <span>Prerequisites: "C-" or higher in IS 2010 OR BCOR 2020.</span>
            prereqs = ""
            enroll_body = get_card(desc_soup, "Enrollment Information")
            if enroll_body:
                for span in enroll_body.find_all("span"):
                    text = clean(span.get_text())
                    if re.match(r"[Pp]rerequisite", text):
                        raw = re.split(r"[Pp]rerequisites?\s*:", text, maxsplit=1)[-1]
                        prereqs = extract_prereq_codes(raw, current_code=code)
                        break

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
        for c in courses[:5]:
            print(f"  {c['Course Code']} | {c['Course Name'][:50]}")
            print(f"    desc:    {c['Description'][:100]}")
            print(f"    prereqs: {c['Prerequisites']}")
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
    main()