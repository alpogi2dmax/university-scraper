"""
Program Name Cleanup — BHCC, DCC, KCC
Updates program names from subject code abbreviations to full names.

Run:
    python3 cleanup_program_names.py --test   # preview only
    python3 cleanup_program_names.py          # apply updates
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# ── BHCC (Bunker Hill Community College) ─────────────────────────────────────
# Source: course type dropdown on catalog page
BHCC_MAP = {
    "ACC": "Accounting",
    "AHE": "Allied Health",
    "ARB": "Arabic",
    "AST": "Astronomy",
    "BIO": "Biology",
    "BME": "Biomedical Engineering",
    "BUS": "Business",
    "CHM": "Chemistry",
    "CHN": "Chinese",
    "CIT": "Computers",
    "CMT": "Computer Media Technology",
    "COM": "Communication",
    "CSC": "Computer Science",
    "CTC": "Computed Tomography",
    "CRJ": "Criminal Justice",
    "CUL": "Culinary Arts",
    "ECE": "Early Childhood Education",
    "ECO": "Economics",
    "EDU": "Education",
    "ELE": "Electric Power Utility",
    "EMR": "Emergency Medical Responder",
    "EMS": "Emergency Medical Services",
    "EMT": "Emergency Medical Technician",
    "ENG": "English",
    "ENR": "Environmental",
    "ENV": "Environmental Science",
    "EPU": "Electric Power Utility",
    "ESL": "English as a Second Language",
    "ESM": "Emergency Services Management",
    "ETN": "Electronics Technology",
    "FIN": "Finance",
    "FLM": "Film",
    "FPS": "Fire Protection Systems",
    "FRE": "French",
    "GEO": "Geography",
    "GER": "German",
    "GIS": "Geographic Information Systems",
    "HIS": "History",
    "HON": "Honors",
    "HRT": "Horticulture",
    "HSV": "Human Services",
    "HUM": "Humanities",
    "INT": "Interior Design",
    "ITL": "Italian",
    "JPN": "Japanese",
    "KOR": "Korean",
    "LIT": "Literature",
    "MAC": "Machine Tool Technology",
    "MAN": "Management",
    "MAT": "Mathematics",
    "MIG": "Migration Studies",
    "MLA": "Medical Laboratory",
    "MLT": "Medical Laboratory Technology",
    "MRC": "Marine Science",
    "MUS": "Music",
    "NHP": "Natural Health Professions",
    "NUR": "Nursing",
    "OIM": "Office Information Management",
    "PHL": "Philosophy",
    "PHY": "Physics",
    "PLG": "Paralegal",
    "PMT": "Phlebotomy",
    "POR": "Portuguese",
    "PSC": "Political Science",
    "PSY": "Psychology",
    "RDG": "Reading",
    "REL": "Religion",
    "RUS": "Russian",
    "SCI": "Science",
    "SGT": "Surgical Technology",
    "SOC": "Sociology",
    "SON": "Sonography",
    "SPM": "Sports Management",
    "SPN": "Spanish",
    "SWK": "Social Work",
    "THR": "Theatre",
    "VMA": "Visual & Media Arts",
}

# ── DCC (Delgado Community College) ──────────────────────────────────────────
DCC_MAP = {
    "ACCT": "Accounting",
    "ADOT": "Administrative Office Technology",
    "AERO": "Aerospace Studies (AFROTC)",
    "ALIT": "Academic Literacy",
    "ANTH": "Anthropology",
    "ARCH": "Architecture",
    "ASLS": "American Sign Language Studies",
    "BARB": "Barbering",
    "BIOL": "Biology",
    "BTEC": "Biotechnology",
    "BUSG": "Business General",
    "BUSL": "Business Law",
    "CDYC": "Child Development & Youth Care",
    "CHEM": "Chemistry",
    "CMIN": "Computer Information Science",
    "CNET": "Computer Networking",
    "COMD": "Communication Disorders",
    "COSM": "Cosmetology",
    "CRPT": "Carpentry",
    "CRJU": "Criminal Justice",
    "CSCI": "Computer Science",
    "DENT": "Dental Hygiene",
    "DIET": "Dietetics",
    "DSGN": "Design",
    "ECED": "Early Childhood Education",
    "ECON": "Economics",
    "EDUC": "Education",
    "ELEC": "Electrical Technology",
    "EMSP": "Emergency Medical Services",
    "ENGL": "English",
    "ENGR": "Engineering",
    "ENVS": "Environmental Science",
    "FILM": "Film",
    "FREN": "French",
    "GEOG": "Geography",
    "GEOL": "Geology",
    "HIST": "History",
    "HORT": "Horticulture",
    "HOSP": "Hospitality Management",
    "INTD": "Interior Design",
    "JOUR": "Journalism",
    "MATH": "Mathematics",
    "MEDI": "Media",
    "MUSC": "Music",
    "NURS": "Nursing",
    "NUTR": "Nutrition",
    "OATA": "Office Administration",
    "PHAR": "Pharmacy Technology",
    "PHIL": "Philosophy",
    "PHOT": "Photography",
    "PHYS": "Physics",
    "PSYC": "Psychology",
    "PTEC": "Process Technology",
    "RADT": "Radiologic Technology",
    "RESP": "Respiratory Therapy",
    "SOCI": "Sociology",
    "SPAN": "Spanish",
    "SPCH": "Speech",
    "SURG": "Surgical Technology",
    "WELD": "Welding",
}

# ── KCC (Kellogg Community College) ──────────────────────────────────────────
KCC_MAP = {
    "ACCO": "Accounting",
    "AGRI": "Agriculture",
    "ALHE": "Allied Health",
    "ANIM": "Animation",
    "ANTH": "Anthropology",
    "ART":  "Art",
    "ASTR": "Astronomy",
    "AVIA": "Aviation",
    "BIOL": "Biology",
    "BUAD": "Business Administration",
    "BUEN": "Business Entrepreneurship",
    "CET":  "Computer & Electronics Technology",
    "CHEM": "Chemistry",
    "COMM": "Communication",
    "CP":   "Computer Programming",
    "CTG":  "Computed Tomography",
    "CRJU": "Criminal Justice",
    "DBA":  "Database Administration",
    "DEHY": "Dental Hygiene",
    "DRAF": "Drafting",
    "ECE":  "Early Childhood Education",
    "ECON": "Economics",
    "EDUC": "Education",
    "ENGL": "English",
    "ENVS": "Environmental Science",
    "ESCI": "Earth Science",
    "FILM": "Film",
    "FINA": "Finance",
    "FREN": "French",
    "GEOG": "Geography",
    "GEOL": "Geology",
    "GERM": "German",
    "HEAL": "Health",
    "HIST": "History",
    "HOSP": "Hospitality",
    "HUSE": "Human Services",
    "HUMA": "Humanities",
    "INEL": "Industrial Electricity",
    "ITEC": "Information Technology",
    "JAPN": "Japanese",
    "JOUR": "Journalism",
    "MATH": "Mathematics",
    "MFGT": "Manufacturing Technology",
    "MLTI": "Medical Laboratory Technology",
    "MUSE": "Music Education",
    "MUSC": "Music",
    "NURS": "Nursing",
    "PHIL": "Philosophy",
    "PHYS": "Physics",
    "POLS": "Political Science",
    "PSYC": "Psychology",
    "RADT": "Radiologic Technology",
    "READ": "Reading",
    "SOCI": "Sociology",
    "SPAN": "Spanish",
    "SPCH": "Speech",
    "SURG": "Surgical Technology",
    "TSRE": "Transitional Studies Reading",
    "WELD": "Welding",
    "General": "General",
}

SCHOOLS = [
    {
        "id":   "ca121276-d56f-4229-85d1-87a3bc92767e",
        "name": "Bunker Hill Community College",
        "map":  BHCC_MAP,
    },
    {
        "id":   "15456efc-8613-4319-a65b-64a3c7eee580",
        "name": "Delgado Community College",
        "map":  DCC_MAP,
    },
    {
        "id":   "b7203559-4cc2-4655-8754-c2f121d386ed",
        "name": "Kellogg Community College",
        "map":  KCC_MAP,
    },
]


def update_school(school, test_mode):
    school_id   = school["id"]
    school_name = school["name"]
    code_map    = school["map"]

    res      = supabase.table("programs").select("id, name").eq("school_id", school_id).execute()
    programs = res.data
    print(f"\n{'='*60}")
    print(f"{school_name} — {len(programs)} programs")
    print(f"{'='*60}")

    updated, skipped, unknown = 0, 0, []

    for prog in programs:
        prog_id  = prog["id"]
        old_name = prog["name"]
        new_name = code_map.get(old_name)

        if new_name is None:
            unknown.append(old_name)
            skipped += 1
            continue

        if new_name == old_name:
            skipped += 1
            continue

        print(f"  {'[TEST] ' if test_mode else ''}UPDATE  {old_name:12s} → {new_name}")
        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update({"name": new_name}).eq("id", prog_id).execute()
                    break
                except Exception as e:
                    if attempt == 2: print(f"    ERROR: {e}")
                    else: time.sleep(2 ** attempt)
            time.sleep(0.1)
        updated += 1

    print(f"\n  {'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"\n  Unmapped ({len(unknown)}) — add to map:")
        for n in sorted(unknown):
            print(f'    "{n}": "",')


def main(test_mode=False):
    for school in SCHOOLS:
        update_school(school, test_mode)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)