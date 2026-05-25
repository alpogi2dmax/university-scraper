"""
Paradise Valley Community College — Course Scraper → CSV
Source: Maricopa SIS class search filtered to PVCC
URL: https://classes.sis.maricopa.edu/

Strategy:
  1. Iterate through all subject prefixes
  2. For each prefix, fetch PVCC-filtered results from SIS
  3. Parse course code, name, description, prereqs
  4. Dedupe by course code

Run:
    python3 scrape_pvcc.py --test    # first 5 subjects only
    python3 scrape_pvcc.py           # full scrape
Output:
    pvcc_courses.csv
"""

import requests
import csv
import re
import time
import sys
from bs4 import BeautifulSoup

BASE_URL    = "https://classes.sis.maricopa.edu/"
OUTPUT      = "pvcc_courses.csv"
SCHOOL_NAME = "Paradise Valley Community College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

# All subject prefixes from the SIS subject dropdown
SUBJECTS = [
    "AAA","ABE","ABS","ACC","ACU","AES","AET","AFR","AGB","AGL","AGS","AHU",
    "AIM","AIS","AIT","AJS","ALT","AMT","ARB","ARC","ARH","ART","ASB","ASD",
    "ASE","ASL","ASM","AST","AVC","BHS","BIO","BLT","BME","BPC","CAD","CAN",
    "CAP","CCS","CFS","CHI","CHM","CIS","CLD","CNT","COM","CON","CRC","CRE",
    "CRW","CSC","CSI","CSR","CTE","CTT","CUL","DAE","DAH","DAN","DFT","DHE",
    "DMS","ECE","ECH","ECN","EDU","EED","EEE","EEG","EEP","EFE","ELC","ELE",
    "EMT","ENG","ENH","ENV","EPD","EPS","EQS","ESL","ESOL","EXS","FAC","FCS",
    "FMP","FMT","FON","FOR","FRE","FSC","FYE","GBS","GCU","GED","GER","GIS",
    "GLG","GPH","GRK","GST","GTC","HCC","HCR","HCS","HES","HIM","HIS","HON",
    "HRM","HSM","HST","HUM","HVA","HWC","IBS","IFS","INS","INT","IPH","IPP",
    "ITD","ITS","JPN","JRN","LAS","LAT","LDR","LET","LPC","MAS","MAT","MCO",
    "MDL","MGT","MHL","MIS","MKT","MNG","MNT","MPT","MSP","MST","MTC","MUC",
    "MUE","MUP","NAV","NDT","NUC","NUR","OPT","OSH","OTA","PAD","PAR","PED",
    "PHI","PHS","PHT","PHY","PLB","PME","POS","PSA","PSG","PSY","PTA","RAD",
    "RDG","REA","REC","REL","RES","RPM","SBS","SBU","SGT","SLC","SLP","SOC",
    "SOS","SPA","SPE","SPH","SPT","SSH","STO","SUS","SWU","TEC","THE","THF",
    "THO","THP","TLT","TQM","UAS","UCS","VET","VGP","WAC","WED","WFR","WLD",
    "WRT","WST","YOG",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer":    "https://classes.sis.maricopa.edu/",
})


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def extract_prereqs(text):
    if not text:
        return ""
    m = re.split(r"\bPrerequisite[s]?\s*:", text, maxsplit=1, flags=re.IGNORECASE)
    if len(m) > 1:
        prereq_raw = m[1]
        prereq_raw = re.split(r"\bCorequisite|\bNote:|\bGeneral Education|\bSUN#", prereq_raw)[0]
        codes = re.findall(r"\b([A-Z]{2,5}\d{3}[A-Z]{0,2})\b", prereq_raw)
        if codes:
            return ", ".join(dict.fromkeys(codes))
        return clean(prereq_raw[:300])
    return ""


def fetch_subject(prefix):
    """Fetch PVCC classes for a subject prefix from SIS."""
    params = {
        "keywords":        prefix,
        "all_classes":     "true",
        "institutions[]":  "PVCC",
        "subject":         prefix,
    }
    try:
        resp = SESSION.get(BASE_URL, params=params, timeout=30)
        if resp.status_code != 200:
            return []
        return parse_classes(resp.text, prefix)
    except Exception as e:
        print(f"  ERROR: {e}")
        return []


def parse_classes(html, prefix):
    """Parse course entries from SIS results page."""
    soup    = BeautifulSoup(html, "html.parser")
    courses = []
    seen    = set()

    # SIS renders each course as an h2 with format:
    # "ACC111: Financial Accounting I – 3 credits"
    # Followed by description text, then class schedule rows
    for h2 in soup.find_all("h2"):
        text = clean(h2.get_text())

        # Match course header: CODE: Name – N credits
        m = re.match(
            r"^([A-Z]{2,6}\d{3}[A-Z]{0,2})\s*[:\-–]\s*(.+?)(?:\s+[–\-]\s+\d[\d\.]*\s+credits?)?$",
            text, re.IGNORECASE
        )
        if not m:
            continue

        code      = m.group(1).strip()
        name      = clean(re.sub(r"\s*[–\-]\s*\d[\d\.]*\s+credits?.*$", "", m.group(2), flags=re.IGNORECASE))

        if code in seen:
            continue
        seen.add(code)

        prog_name = re.match(r"^([A-Z]+)", code).group(1)

        # Get description: find the next <p> or text node after h2
        description = ""
        prereqs     = ""

        nxt = h2.find_next_sibling()
        while nxt:
            if nxt.name in ["h2", "h3"]:
                break
            if nxt.name in ["p", "div", "section"]:
                t = clean(nxt.get_text())
                if t and len(t) > 15:
                    # Skip if it looks like a schedule row (has class numbers/times)
                    if not re.search(r"\d{5}\s+\w+.*\d{1,2}:\d{2}", t):
                        description = t
                        break
            nxt = nxt.find_next_sibling()

        prereqs = extract_prereqs(description)
        if prereqs:
            description = re.split(r"\bPrerequisite[s]?\s*:", description,
                                   maxsplit=1, flags=re.IGNORECASE)[0]
        description = re.split(r"\bNote:\s*|\bGeneral Education|\bSUN#", description)[0]
        description = clean(description)

        courses.append({
            "School Name":   SCHOOL_NAME,
            "Type":          SCHOOL_TYPE,
            "Program Name":  prog_name,
            "Credential":    "",
            "Course Code":   code,
            "Course Name":   name,
            "Description":   description,
            "Prerequisites": prereqs,
        })

    return courses


def main(test_mode=False):
    print(f"Scraping {SCHOOL_NAME}...")
    print(f"Source: Maricopa SIS (PVCC filter)\n")

    subjects = SUBJECTS[:5] if test_mode else SUBJECTS
    if test_mode:
        print(f"TEST MODE — subjects: {subjects}\n")

    all_courses = []
    seen_codes  = set()

    for i, prefix in enumerate(subjects, 1):
        print(f"[{i:3d}/{len(subjects)}] {prefix:6s}...", end=" ", flush=True)
        courses = fetch_subject(prefix)

        new = 0
        for c in courses:
            if c["Course Code"] not in seen_codes:
                seen_codes.add(c["Course Code"])
                all_courses.append(c)
                new += 1

        print(f"{new} courses")

        if test_mode and courses:
            for c in courses[:2]:
                print(f"    {c['Course Code']:10s} | {c['Course Name'][:45]}")
                print(f"    desc:    {c['Description'][:80]}")
                print(f"    prereqs: {c['Prerequisites'] or '-'}")

        time.sleep(0.4)

    if not test_mode:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"\nDone! Saved {len(all_courses):,} courses → {OUTPUT}")
    else:
        print(f"\nTEST COMPLETE — {len(all_courses)} courses")


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)