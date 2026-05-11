import pdfplumber
import csv
import re
import requests
import io
import os

PDF_URL = "https://registrar.ucla.edu/media/524"  # 2025-26 courses PDF

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereq_codes(text, current_code=""):
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{2,8}\s+\d{1,3}[A-Z]{0,2})\b", text)
    seen = set()
    result = []
    for c in [clean(c) for c in codes if clean(c) != current_code]:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


def parse_pdf(pdf_bytes):
    courses = []
    dept_name = ""
    buffer = []

    dept_header = re.compile(
        r"UCLA General Catalog 2025-26\s+(.+?)\s+Courses\s*/\s*\d+"
    )

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        print(f"Total pages: {len(pdf.pages)}")

        for i, page in enumerate(pdf.pages):
            if i % 50 == 0:
                print(f"  Processing page {i}...")

            text = page.extract_text()
            if not text:
                continue

            for line in text.split("\n"):
                line = clean(line)
                if not line:
                    continue

                dept_match = dept_header.match(line)
                if dept_match:
                    if buffer and dept_name:
                        courses.extend(parse_dept_block(dept_name, buffer))
                    dept_name = clean(dept_match.group(1))
                    buffer = []
                    continue

                buffer.append(line)

    # Last dept
    if buffer and dept_name:
        courses.extend(parse_dept_block(dept_name, buffer))

    return courses


def parse_dept_block(dept_name, lines):
    courses = []
    # Join lines into one blob, then split on course entries
    text = " ".join(lines)

    # Pattern: number/letter + period + title + (units) + description
    # e.g. "32. Introduction to CS II. (4) Lecture, ..."
    pattern = re.compile(
        r"(\b[A-Z]?\d{1,3}[A-Z]{0,2}[A-Z]?)\.\s+([A-Z][^.]+?)\.\s+\([\d\s\-to]+\)\s+([^0-9A-Z][^.]+(?:\.[^0-9])*)"
    )

    # Simpler approach: split on number-dot patterns
    entries = re.split(r"(?=\b[A-Z]?\d{1,3}[A-Z]{0,2}[A-Z]?\.\s+[A-Z])", text)

    for entry in entries:
        entry = clean(entry)
        if not entry:
            continue

        # Try to match "32. Course Title. (4) Description..."
        m = re.match(
            r"^([A-Z]?\d{1,3}[A-Z]{0,2}[A-Z]?)\.\s+(.+?)\.\s+\([\d\s\-to]+\)\s+(.*)",
            entry,
            re.DOTALL,
        )
        if not m:
            continue

        num = clean(m.group(1))
        name = clean(m.group(2))
        body = clean(m.group(3))

        # Infer subject code from dept name (rough mapping)
        # UCLA PDF uses dept names not codes, so we store dept name as Program Name
        code = f"{dept_name} {num}"

        prereqs = ""
        split = re.split(r"[Rr]equisites?[:/]|[Pp]rerequisites?[:/]", body, maxsplit=1)
        if len(split) > 1:
            prereq_text = split[1]
            # Cut off at next sentence
            prereq_sentence = re.split(r"\.\s+[A-Z]", prereq_text)[0]
            prereqs = extract_prereq_codes(prereq_sentence, current_code=code)
            body = clean(split[0])

        # Trim description at known stop phrases
        for stop in ["P/NP", "Letter grading", "S/U grading", "May be repeated"]:
            if stop in body:
                body = body.split(stop)[0]
        body = clean(body)

        if name and len(name) > 3:
            courses.append({
                "School Name": "University of California, Los Angeles",
                "Type": "Public University",
                "Program Name": dept_name,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": body,
                "Prerequisites": prereqs,
            })

    return courses


def main():
    pdf_path = "ucla_catalog.pdf"

    if not os.path.exists(pdf_path):
        print("Downloading UCLA course catalog PDF...")
        resp = requests.get(PDF_URL, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        with open(pdf_path, "wb") as f:
            f.write(resp.content)
        print(f"Saved to {pdf_path}")

    print("Parsing PDF...")
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    courses = parse_pdf(pdf_bytes)

    print(f"Found {len(courses)} courses total")

    # Quick preview
    for c in courses[:3]:
        print(c)
        print()

    with open("ucla_courses.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "School Name", "Type", "Program Name", "Credential",
            "Course Code", "Course Name", "Description", "Prerequisites",
        ])
        writer.writeheader()
        writer.writerows(courses)

    print(f"\nSaved {len(courses)} courses to ucla_courses.csv")


if __name__ == "__main__":
    main()