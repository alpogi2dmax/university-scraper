"""
Valencia College Course Scraper
Catalog: https://catalog.valenciacollege.edu/coursedescriptions/coursesoffered/
System:  Static HTML — one page per subject, table with alternating header/desc rows
Output:  valencia_courses.csv

Run:
    python3 scrape_valencia.py --test    # first 5 subjects only, prints sample rows
    python3 scrape_valencia.py           # full scrape (~170 subjects)
"""

import csv
import re
import sys
import time
import requests
from bs4 import BeautifulSoup

BASE    = "https://catalog.valenciacollege.edu"
OUTPUT  = "valencia_courses.csv"

SCHOOL_NAME = "Valencia College"
SCHOOL_TYPE = "Community College"

FIELDNAMES = [
    "School Name", "Type", "Program Name", "Credential",
    "Course Code", "Course Name", "Description", "Prerequisites",
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://catalog.valenciacollege.edu/",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
})

# All subjects from index page (hard-coded — avoids needing to re-fetch the index)
SUBJECTS = [
    ("ACG", "Accounting-General", "acg"), ("AFA", "Afro-American Studies", "afa"),
    ("AMH", "American History", "amh"), ("AML", "American Literature", "aml"),
    ("ANT", "Anthropology", "ant"), ("AOM", "Agricult Operations Mngt", "aom"),
    ("APA", "Applied Accounting", "apa"), ("ARA", "Arabic", "ara"),
    ("ARC", "Architecture", "arc"), ("ARE", "Art Education", "are"),
    ("ARH", "Art History", "arh"), ("ART", "Art", "art"),
    ("ASC", "Aviation Science", "asc"), ("ASL", "American Sign Language", "asl"),
    ("AST", "Astronomy", "ast"), ("AVM", "Aviation Management", "avm"),
    ("BCN", "Building Construction", "bcn"), ("BCT", "Bldg Construction Trades", "bct"),
    ("BOT", "Botany", "bot"), ("BSC", "Biological Sciences", "bsc"),
    ("BUL", "Business Law", "bul"), ("CAI", "Computing Artificial Intelligence", "cai"),
    ("CAP", "Computer Applications", "cap"), ("CCJ", "Criminal Justice", "ccj"),
    ("CEN", "Computer Engineering", "cen"), ("CET", "Computer Engineering Tech", "cet"),
    ("CGS", "Computer General Studies", "cgs"), ("CHM", "Chemistry", "chm"),
    ("CIS", "Comp Sci & Info Systems", "cis"), ("CJC", "Crim Justice Corrections", "cjc"),
    ("CJD", "Crim Justice Development", "cjd"), ("CJE", "Criminal Justice", "cje"),
    ("CJJ", "Criminal Justice", "cjj"), ("CJK", "Crim Justice Institute", "cjk"),
    ("CJL", "Criminal Justice", "cjl"), ("CLP", "Clinical Psychology", "clp"),
    ("CNT", "Computer Network Technology", "cnt"), ("COM", "Communications", "com"),
    ("COP", "Computer Programming", "cop"), ("COT", "Computing Theory", "cot"),
    ("CRW", "Creative Writing", "crw"), ("CTS", "Computer Tech & Skills", "cts"),
    ("CVT", "Cardiovascular Technology", "cvt"), ("DAA", "Dance Activities", "daa"),
    ("DEH", "Dental Hygiene", "deh"), ("DEP", "Developmental Psych", "dep"),
    ("DES", "Dental Support", "des"), ("DIG", "Digital Media Tech", "dig"),
    ("DSC", "Domestic Security", "dsc"), ("EAP", "English for Acad Purposes", "eap"),
    ("ECO", "Economics", "eco"), ("EDF", "Educ Foundation & Policy", "edf"),
    ("EDG", "Education General", "edg"), ("EDP", "Educational Psychology", "edp"),
    ("EEC", "Education Early Childhood", "eec"), ("EET", "Elect Engineering Tech", "eet"),
    ("EEX", "Educ Exceptional Child", "eex"), ("EGN", "Engineering General", "egn"),
    ("EGS", "Engineering Support", "egs"), ("EME", "Education Technology & Media", "eme"),
    ("EMS", "Emergency Medical Services", "ems"), ("ENC", "English Composition", "enc"),
    ("ENG", "English General", "eng"), ("ENL", "English Literature", "enl"),
    ("ENY", "Entomology", "eny"), ("EPI", "Educator Prep Institute", "epi"),
    ("ESC", "Earth Science", "esc"), ("ETC", "Engineering Tech Civil", "etc"),
    ("ETD", "Engineering Tech Drafting", "etd"), ("ETI", "Engineering Tech Indust", "eti"),
    ("ETM", "Energy Management & Controls Technology", "etm"), ("ETP", "Engineering Tech Power", "etp"),
    ("ETS", "Engineering Technologies", "ets"), ("EUH", "European History", "euh"),
    ("EVR", "Environmental Studies", "evr"), ("EVS", "Environmental Science", "evs"),
    ("FAS", "Fishery & Aquacultural Science", "fas"), ("FFP", "Fire Fighting & Protection", "ffp"),
    ("FIL", "Film", "fil"), ("FIN", "Finance", "fin"),
    ("FOS", "Food Science", "fos"), ("FRE", "French", "fre"),
    ("FSS", "Food Service Systems", "fss"), ("GEA", "Geography Regional Areas", "gea"),
    ("GEB", "General Business", "geb"), ("GER", "German", "ger"),
    ("GLY", "Geology", "gly"), ("GRA", "Graphic Arts", "gra"),
    ("HFT", "Hospitality Management", "hft"), ("HIM", "Health Information Management", "him"),
    ("HIS", "Gen History/Histriography", "his"), ("HLP", "Health Leisure & Phys Ed", "hlp"),
    ("HOS", "Horticultural Sciences", "hos"), ("HSA", "Health Services Admin", "hsa"),
    ("HSC", "Health Sciences", "hsc"), ("HUM", "Humanities", "hum"),
    ("HUN", "Human Nutrition", "hun"), ("IDH", "Interdisciplinary Honors", "idh"),
    ("INP", "Industrial/Applied Psych", "inp"), ("INR", "International Relations", "inr"),
    ("INT", "Interpreting", "int"), ("IPM", "Integrated Pest Management", "ipm"),
    ("ISS", "Interdisciplinary Social Scien", "iss"), ("JOU", "Journalism", "jou"),
    ("LAE", "Language Arts & English Education", "lae"), ("LAT", "Latin Language Studies", "lat"),
    ("LDE", "Landscape Design", "lde"), ("LDR", "Leadership", "ldr"),
    ("LIS", "Library & Info Science", "lis"), ("LIT", "Literature", "lit"),
    ("MAC", "Math Calc/Pre-Calc", "mac"), ("MAE", "Mathematics Education", "mae"),
    ("MAN", "Management", "man"), ("MAP", "Mathematics Applied", "map"),
    ("MAR", "Marketing", "mar"), ("MAT", "Mathematics", "mat"),
    ("MCB", "Microbiology", "mcb"), ("MET", "Meteorology", "met"),
    ("MGF", "Mathematical Thinking in Context", "mgf"), ("MKA", "Marketing Applications", "mka"),
    ("MMC", "Mass Media Communications", "mmc"), ("MNA", "Management Applied", "mna"),
    ("MSL", "Military Science & Leader", "msl"), ("MTB", "Math Tech & Business", "mtb"),
    ("MUC", "Music Composition", "muc"), ("MUE", "Music Education", "mue"),
    ("MUL", "Music-Literature", "mul"), ("MUM", "Music-Commercial", "mum"),
    ("MUN", "Music Ensembles", "mun"), ("MUO", "Opera/Musical Theater", "muo"),
    ("MUS", "Music", "mus"), ("MUT", "Music-Theory", "mut"),
    ("MVB", "Applied Music Brasses", "mvb"), ("MVK", "Applied Music Keyboard", "mvk"),
    ("MVP", "Applied Music Percussion", "mvp"), ("MVS", "Applied Music Strings", "mvs"),
    ("MVV", "Applied Music-Voice", "mvv"), ("MVW", "Applied Music Woodwinds", "mvw"),
    ("NUR", "Nursing", "nur"), ("OCB", "Biological Oceanography", "ocb"),
    ("OCE", "General Oceanography", "oce"), ("ORH", "Ornamental Horticulture", "orh"),
    ("OST", "Office Systems Technology", "ost"), ("PAD", "Public Administration", "pad"),
    ("PAX", "Peace Studies", "pax"), ("PEL", "PE Act/Land Object Orient", "pel"),
    ("PEM", "PE Act/Land Performance", "pem"), ("PEN", "Activity/Water-Snow Based", "pen"),
    ("PET", "Physical Ed Theory", "pet"), ("PGY", "Photography", "pgy"),
    ("PHC", "Public Health Concentration", "phc"), ("PHI", "Philosophy", "phi"),
    ("PHY", "Physics", "phy"), ("PLA", "Paralegal/Legal Assist/Adm", "pla"),
    ("PLP", "Plant Pathology", "plp"), ("PLS", "Plant Science", "pls"),
    ("POR", "Portuguese", "por"), ("POS", "Political Science", "pos"),
    ("PSC", "Physical Sciences", "psc"), ("PSY", "Psychology", "psy"),
    ("PUR", "Public Relations", "pur"), ("REA", "Reading", "rea"),
    ("RED", "Reading Education", "red"), ("REE", "Real Estate", "ree"),
    ("REL", "Religion", "rel"), ("RET", "Respiratory Care", "ret"),
    ("RMI", "Risk Manag & Insurance", "rmi"), ("RTE", "Radiologic Technology", "rte"),
    ("SBM", "Small Business Management", "sbm"), ("SCE", "Science Education", "sce"),
    ("SLS", "Student Life Skills", "sls"), ("SON", "Sonography", "son"),
    ("SOP", "Social Psychology", "sop"), ("SPC", "Speech Communication", "spc"),
    ("SPN", "Spanish", "spn"), ("SSE", "Social Science Education", "sse"),
    ("STA", "Statistics", "sta"), ("SUR", "Surveying & Related Areas", "sur"),
    ("SWS", "Soil Science", "sws"), ("SYG", "Sociology General", "syg"),
    ("TAR", "Technical Architecture", "tar"), ("TAX", "Taxation", "tax"),
    ("THE", "Theater Stdies/Gen Resour", "the"), ("TPA", "Theater Production & Admin", "tpa"),
    ("TPP", "Theater Peformance/Trng", "tpp"), ("TSL", "Teaching English as a Second Language", "tsl"),
    ("VEC", "Vegetable Crops", "vec"), ("WOH", "World History", "woh"),
]


def get_soup(url, retries=3):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt + 1  # 2s, 3s, 5s
                time.sleep(wait)
            else:
                raise


def parse_prereqs(after_label):
    """
    Split text after 'Prerequisite: ' into (prereqs_str, description_remainder).

    Four-stage boundary detection:
    1. Newline  — multi-line cell: prereq on first line, desc on next
    2. Period   — 'COP 1000C. Hands on study...'
    3. lowercase→Capital — 'department approval Introduction to basic...'
    4. [A-Z0-9]→Capital  — 'APA 1111C A study of...' / 'COP 1000C Continuation...'
    """
    # Case 1: explicit newline (preserved from <br> or multi-para cell)
    nl = after_label.find('\n')
    if nl != -1:
        return after_label[:nl].strip(), after_label[nl:].strip()

    # Case 2: period before prose sentence
    sentence_break = re.search(r'\.\s+([A-Z][a-z])', after_label)
    if sentence_break:
        prereq = after_label[:sentence_break.start()].strip()
        rest   = after_label[sentence_break.start() + 1:].strip()
        return prereq, rest

    # Case 3: lowercase word → Capital word beginning prose
    # e.g. 'Art 1300C or department approval Introduction to basic...'
    # Exclude short connectors (or, and, to, of, a) as the lowercase trigger word
    m3 = re.search(r'(?<!\bor)(?<!\band)(?<!\bto)(?<!\bof)\b([a-z]{4,})\s+([A-Z][a-z]+(?:\s+[a-z]|\s+to\b|\s+of\b|\s+the\b|\s+a\b))', after_label)
    if m3:
        prereq = after_label[:m3.start(1) + len(m3.group(1))].strip()
        rest   = after_label[m3.start(2):].strip()
        return prereq, rest

    # Case 4: [A-Z0-9] → Capital word followed by lowercase word
    # e.g. 'APA 1111C A study of...' or 'ART 1300C Seminars offered...'
    m4 = re.search(r'([A-Z0-9])\s+([A-Z]\w*\s+[a-z])', after_label)
    if m4:
        prereq = after_label[:m4.start(1) + 1].strip()
        rest   = (m4.group(2) + after_label[m4.end():]).strip()
        return prereq, rest

    # Fallback: whole string is prereq, no description
    return after_label.strip(), ""


def parse_subject_page(url, subject_code, subject_name):
    """Fetch one subject page and return list of course dicts."""
    try:
        soup = get_soup(url)
    except Exception as e:
        print(f"  ERROR fetching {url}: {e}")
        return []

    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    courses = []
    i = 0

    # Skip header row(s)
    while i < len(rows) and rows[i].find("th"):
        i += 1

    while i < len(rows):
        cells = rows[i].find_all("td")

        # Course header row: "COP 2047C. PYTHON PROGRAMMING." | 3 | 2 | 1
        if cells and cells[0].get_text(strip=True):
            header_text = cells[0].get_text(strip=True)
            m = re.match(r'^([A-Z]{2,4}\s+[\w\-]+)\.\s+(.+?)\.?\s*$', header_text)
            if m:
                code        = m.group(1).strip()
                name_upper  = m.group(2).strip()   # e.g. "PYTHON PROGRAMMING"
                name        = name_upper.title()
                credits_raw = cells[1].get_text(strip=True) if len(cells) > 1 else ""
                try:
                    credits = int(credits_raw)
                except ValueError:
                    credits = credits_raw            # e.g. "1-3" or "variable"

                description   = ""
                prerequisites = ""

                # Peek at next row for description content
                if i + 1 < len(rows):
                    nc = rows[i + 1].find_all("td")
                    if nc:
                        raw = nc[0].get_text("\n", strip=True)
                        # Skip if next row is actually a new course header
                        is_new_course = bool(re.match(r'^[A-Z]{2,4}\s+[\w\-]+\.', raw))
                        if raw and not is_new_course:
                            # Strip the repeated ALL-CAPS course name from start of desc row
                            # Only strip if the raw text literally starts with the course name
                            if raw.upper().startswith(name_upper):
                                raw = raw[len(name_upper):].strip()

                            # Extract prereqs if labeled
                            pl = re.search(
                                r'(?:Pre-?requisite[s]?|Corequisite[s]?|Pre-?/\s*Corequisite[s]?):\s*',
                                raw, re.IGNORECASE
                            )
                            if pl:
                                before_prereq = raw[:pl.start()].strip()
                                after_label   = raw[pl.end():]
                                prerequisites, after_prereq = parse_prereqs(after_label)
                                description = (before_prereq + " " + after_prereq).strip()
                            else:
                                description = raw.strip()

                            # Collapse internal newlines in description to single spaces
                            description = re.sub(r'\s*\n\s*', ' ', description).strip()

                            i += 1  # consume desc row

                courses.append({
                    "School Name":   SCHOOL_NAME,
                    "Type":          SCHOOL_TYPE,
                    "Program Name":  subject_name,
                    "Credential":    "",
                    "Course Code":   code,
                    "Course Name":   name,
                    "Description":   description,
                    "Prerequisites": prerequisites,
                })
        i += 1

    return courses


def print_sample(courses, n=8):
    """Print a formatted preview of parsed courses."""
    sample = [c for c in courses if c["Description"]][:n]
    if not sample:
        sample = courses[:n]
    print(f"\n{'─'*72}")
    print(f"  Sample output ({len(sample)} courses with descriptions shown):")
    print(f"{'─'*72}")
    for c in sample:
        print(f"  [{c['Course Code']}] {c['Course Name']}")
        print(f"    program:  {c['Program Name']}")
        print(f"    prereqs:  {c['Prerequisites'] or '—'}")
        print(f"    desc:     {c['Description'][:110] or '—'}")
        print()


def main(test_mode=False):
    subjects = SUBJECTS[:5] if test_mode else SUBJECTS
    label = "TEST MODE — first 5 subjects" if test_mode else f"{len(subjects)} subjects"
    print(f"Valencia College Course Scraper — {label}\n")

    # Warm up session
    try:
        SESSION.get(BASE + "/coursedescriptions/coursesoffered/", timeout=15)
        time.sleep(0.5)
    except Exception:
        pass

    all_courses = []
    total = len(subjects)
    for idx, (code, name, slug) in enumerate(subjects, 1):
        url = f"{BASE}/coursedescriptions/coursesoffered/{slug}/"
        print(f"[{idx:3d}/{total}] {code}: {name}", end=" ... ", flush=True)
        courses = parse_subject_page(url, code, name)
        print(f"{len(courses)} courses")
        all_courses.extend(courses)
        time.sleep(1.0)

    print(f"\nTotal: {len(all_courses)} courses parsed")

    if test_mode:
        print_sample(all_courses, n=8)
        print("TEST COMPLETE — no CSV written.\nRun without --test to do the full scrape.")
    else:
        with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(all_courses)
        print(f"Saved → {OUTPUT}")
        print_sample(all_courses, n=5)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)