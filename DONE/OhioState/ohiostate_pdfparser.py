import requests
import pdfplumber
import csv
import re
import io

PDF_URL = "https://registrar.osu.edu/media/1cojczyq/course-offerings-bulletin-2025-2026-final.pdf"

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
    # OSU uses 4-digit numbers: "MATH 1151", "CSE 2221"
    codes = re.findall(r"\b([A-Z]{2,8}\s+\d{4}[A-Z]?)\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_bulletin(pdf_path):
    courses = []
    current_dept = ""

    # OSU course pattern: "1101.01 Beginning French II U 4"
    # or with dept prefix: "ACCTMIS 2200 ..."
    course_line = re.compile(
        r"^([A-Z]{2,8})\s+(\d{4}(?:\.\d{2})?)\s+(.+?)\s+([UGDMLOPVugdmlopv])\s+(\d+(?:\.\d+)?)$"
    )
    dept_line = re.compile(r"^([A-Z]{3,8})\s*$")

    with pdfplumber.open(pdf_path) as pdf:
        print(f"Total pages: {len(pdf.pages)}")
        full_text = ""
        for i, page in enumerate(pdf.pages):
            if i % 50 == 0:
                print(f"  Reading page {i}...")
            t = page.extract_text()
            if t:
                full_text += t + "\n"

    lines = full_text.split("\n")
    i = 0
    while i < len(lines):
        line = clean(lines[i])

        # Check for dept header (standalone subject code)
        dm = dept_line.match(line)
        if dm and len(line) <= 8:
            current_dept = line
            i += 1
            continue

        # Check for course line
        cm = course_line.match(line)
        if cm:
            subj = cm.group(1)
            num = cm.group(2)
            name = clean(cm.group(3))
            code = f"{subj} {num}"

            # Gather description from next lines until next course or dept
            desc_lines = []
            j = i + 1
            while j < len(lines):
                next_line = clean(lines[j])
                if not next_line:
                    j += 1
                    continue
                if course_line.match(next_line) or dept_line.match(next_line):
                    break
                desc_lines.append(next_line)
                j += 1

            body = " ".join(desc_lines)

            # Extract prereqs
            prereqs = ""
            prereq_split = re.split(r"[Pp]rereq[s]?\s*:", body, maxsplit=1)
            if len(prereq_split) > 1:
                prereq_text = prereq_split[1].split(".")[0]
                prereqs = extract_prereq_codes(prereq_text, current_code=code)
                description = clean(prereq_split[0])
            else:
                description = body

            courses.append({
                "School Name": "Ohio State University",
                "Type": "Public University",
                "Program Name": current_dept or subj,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs,
            })
            i = j
        else:
            i += 1

    return courses


def test():
    pdf_path = "osu_bulletin.pdf"
    import os
    if not os.path.exists(pdf_path):
        print("Downloading OSU Course Bulletin PDF...")
        resp = SESSION.get(PDF_URL, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        with open(pdf_path, "wb") as f:
            f.write(resp.content)
        print(f"Saved {len(resp.content):,} bytes")

    print("Parsing PDF...")
    courses = parse_bulletin(pdf_path)
    print(f"Found {len(courses)} courses")
    for c in courses[:5]:
        print(f"  {c['Course Code']} | {c['Course Name'][:50]} | prereqs: {c['Prerequisites']}")


def main():
    pdf_path = "osu_bulletin.pdf"
    import os
    if not os.path.exists(pdf_path):
        print("Downloading OSU Course Bulletin PDF...")
        resp = SESSION.get(PDF_URL, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        with open(pdf_path, "wb") as f:
            f.write(resp.content)

    print("Parsing PDF...")
    courses = parse_bulletin(pdf_path)
    print(f"Found {len(courses)} courses")

    with open("osu_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(courses)

    print(f"Saved to osu_courses.csv")


if __name__ == "__main__":
    test()