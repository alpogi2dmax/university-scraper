"""
University of Oklahoma — Course Catalog Scraper
Catalog: https://ou-public.courseleaf.com/courses/
System:  Courseleaf (server-rendered, plain requests)
Output:  ou_courses.csv

Course format on each subject page:
  <div class="courseblock">
    <p class="courseblocktitle">
      <strong>NAS 1013. Introduction to Native American Studies. 3 Credit Hours.</strong>
    </p>
    <p class="courseblockdesc">Description text. Prerequisite: ...</p>
  </div>

Run:
    pip install requests beautifulsoup4
    python scrape_ou.py
"""

import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE = "https://ou-public.courseleaf.com"
INDEX_URL = f"{BASE}/courses/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ── helpers ──────────────────────────────────────────────────────────────────

def clean(text: str) -> str:
    """Collapse whitespace."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def extract_prereqs(text: str, current_code: str = "") -> str:
    """
    Pull course codes from a prerequisite string.
    OU format: 'CS 2334', 'MATH 2924', 'ACCT 2113'
    OU uses 4-digit course numbers.
    """
    if not text:
        return ""
    codes = re.findall(r"\b([A-Z]{1,6}(?:\s+[A-Z]{1,6})*\s+\d{4}[A-Z]?)\b", text)
    seen: set[str] = set()
    result = []
    for c in [clean(c) for c in codes]:
        if c and c != current_code and c not in seen:
            seen.add(c)
            result.append(c)
    return ", ".join(result)


# ── index page ────────────────────────────────────────────────────────────────

def get_subject_links() -> list[tuple[str, str]]:
    """
    Fetch the course index and return [(subject_name, full_url), ...].
    Links look like:  /courses/acct/  /courses/cl_c/  /courses/nas/
    The link text is the subject name, e.g. 'ACCT-Accounting'.
    """
    resp = SESSION.get(INDEX_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    subjects: list[tuple[str, str]] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "")
        # Match /courses/<slug>/ — exactly one path segment after /courses/
        if re.search(r"^/courses/[a-z0-9_]+/$", href):
            full_url = BASE + href
            if full_url in seen:
                continue
            seen.add(full_url)

            raw_name = clean(a.get_text())
            # Strip leading code prefix: "ACCT-Accounting" → "Accounting"
            #                            "CL C-Classical Culture" → "Classical Culture"
            #                            "NAS-Native American Studies" → "Native American Studies"
            name = re.sub(r"^[A-Z][A-Z0-9 _]*-", "", raw_name).strip()
            if not name:
                name = raw_name  # fallback: keep as-is

            subjects.append((name, full_url))

    return subjects


# ── subject page ──────────────────────────────────────────────────────────────

def scrape_subject(subject_name: str, url: str) -> list[dict]:
    """
    Scrape one subject page and return a list of course dicts.

    Courseleaf page structure (OU):
      <div class="courseblock">
        <p class="courseblocktitle">
          <strong>NAS 1013. Introduction to Native American Studies. 3 Credit Hours.</strong>
        </p>
        <p class="courseblockdesc">
          Description text. Prerequisite: NAS 1013 or permission of instructor. (F, Sp)
        </p>
      </div>

    Title parsing:
      "NAS 1013. Introduction to Native American Studies. 3 Credit Hours."
       ^^^^^^^^  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^  ^^^^^^^^^^^^^
       code       name                                        credits (discarded)
    """
    for attempt in range(3):
        try:
            resp = SESSION.get(url, timeout=30)
            resp.raise_for_status()
            break
        except Exception as exc:
            if attempt == 2:
                raise
            wait = (attempt + 1) * 3
            print(f"  Retrying in {wait}s… ({exc})")
            time.sleep(wait)

    soup = BeautifulSoup(resp.text, "html.parser")
    courses: list[dict] = []

    for block in soup.select("div.courseblock"):
        # ── title ────────────────────────────────────────────────────────────
        title_el = block.select_one(
            "p.courseblocktitle, h2.courseblocktitle, .cb_title"
        )
        if not title_el:
            continue

        # Use the <strong> inside if present (avoids extra whitespace nodes)
        strong = title_el.select_one("strong")
        title_text = clean((strong or title_el).get_text(" "))

        # Remove cross-listing slash: "CS 2334/CS 2334H …" → keep first code only
        title_text = re.sub(r"/[A-Z]{1,6}(?:\s+[A-Z]{1,6})*\s+\d{4}[A-Z]?", "", title_text)

        # Pattern: CODE. Name. N Credit Hours.
        #   e.g.  "NAS 1013. Introduction to Native American Studies. 3 Credit Hours."
        #   e.g.  "CL C 1113. Civilization. 3 Credit Hours."
        #   e.g.  "GTAR 2000. Freshman and/or Sophomore Secondary Guitar. 1-2 Credit Hours."
        m = re.match(
            r"^([A-Z][A-Z0-9 ]*\s+\d{4}[A-Z]?)\.\s+(.+?)\.\s+[\d\-–]+ Credit Hours?",
            title_text,
            re.IGNORECASE,
        )
        if not m:
            # Fallback: split on first period
            parts = title_text.split(".", 1)
            if len(parts) < 2:
                continue
            code = clean(parts[0])
            name = clean(parts[1])
            # Strip trailing credit hours from name
            name = re.sub(r"\.\s*[\d\-–]+ Credit Hours?\.?$", "", name, flags=re.IGNORECASE).strip()
        else:
            code = clean(m.group(1))
            name = clean(m.group(2))

        if not code or not name:
            continue

        # ── description + prereqs ─────────────────────────────────────────────
        desc_el = block.select_one("p.courseblockdesc, .cb_desc")
        full_desc = clean(desc_el.get_text(" ")) if desc_el else ""

        description = full_desc
        prereqs = ""

        # OU prereq labels (all variants seen in Courseleaf catalogs)
        prereq_labels = [
            "Prerequisite:",
            "Prerequisites:",
            "Prerequisite/Corequisite:",
            "Prerequisites/Corequisites:",
            "Corequisite:",
            "Corequisites:",
        ]
        for label in prereq_labels:
            if label in full_desc:
                before, _, after = full_desc.partition(label)
                description = clean(before)
                # Take up to the next sentence
                prereq_raw = after.split(".")[0]
                # Stop at cross-listing / note markers
                prereq_raw = re.split(
                    r"\b(Cross[- ]?[Ll]ist|Note:|Credit will not|May not)", prereq_raw
                )[0]
                prereqs = extract_prereqs(prereq_raw, current_code=code)
                break

        # Strip trailing metadata from description (semester offered, gen-ed tags).
        # Loop to handle multiple trailing tags, e.g. "(F, Sp) [IV-AF] ."
        for _ in range(4):
            prev = description
            # Remove trailing gen-ed bracket tag: [IV-AF], [II-LAB], etc.
            description = re.sub(r"\s*\[[\w\s\-]+\]\s*\.?\s*$", "", description).strip()
            # Remove trailing semester tag: (F), (Sp), (Su), (F, Sp), (Irreg.), (Alt. F) etc.
            description = re.sub(
                r"\s*\(\s*(?:F|Sp|Su|Alt\.?\s*(?:F|Sp|Su)?|Irreg\.?)"
                r"(?:[,\s]*(?:F|Sp|Su|Alt\.?\s*(?:F|Sp|Su)?|Irreg\.?))*\s*\)\s*\.?\s*$",
                "",
                description,
            ).strip()
            # Remove stray trailing period or period-space
            description = re.sub(r"\s*\.\s*$", "", description).strip()
            if description == prev:
                break  # nothing left to strip

        # Strip crosslisting notices that ended up in description with no real content
        description = re.sub(
            r"^\s*\(?Cross(?:listed|[- ]?[Ll]ist(?:ed|ing)?)\s+with[^)]*\)?\s*\.?\s*$",
            "",
            description,
            flags=re.IGNORECASE,
        ).strip()

        courses.append(
            {
                "School Name": "University of Oklahoma",
                "Type": "Public University",
                "Program Name": subject_name,
                "Credential": "",
                "Course Code": code,
                "Course Name": name,
                "Description": description,
                "Prerequisites": prereqs,
            }
        )

    return courses


# ── test mode ─────────────────────────────────────────────────────────────────

def test() -> None:
    print("Fetching subject index…")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects\n")

    for subj_name, url in subjects[:3]:
        print(f"Scraping: {subj_name}  ({url})")
        try:
            courses = scrape_subject(subj_name, url)
            print(f"  → {len(courses)} courses")
            for c in courses[:3]:
                print(
                    f"    {c['Course Code']:20s} | {c['Course Name'][:45]:45s} | "
                    f"prereqs: {c['Prerequisites'] or '—'}"
                )
        except Exception as exc:
            print(f"  ERROR: {exc}")
        time.sleep(0.6)


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Fetching subject index…")
    subjects = get_subject_links()
    print(f"Found {len(subjects)} subjects\n")

    all_courses: list[dict] = []
    fieldnames = [
        "School Name", "Type", "Program Name", "Credential",
        "Course Code", "Course Name", "Description", "Prerequisites",
    ]

    for i, (subj_name, url) in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {subj_name}…", end=" ", flush=True)
        try:
            courses = scrape_subject(subj_name, url)
            all_courses.extend(courses)
            print(f"{len(courses)} courses")
        except Exception as exc:
            print(f"ERROR — {exc}")
        time.sleep(0.5)   # polite delay

    out_file = "ou_courses.csv"
    with open(out_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_courses)

    print(f"\n✅  Done! Saved {len(all_courses):,} courses → {out_file}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test()
    else:
        main()