"""
Stony Brook University — Program Name Cleanup
Updates abbreviated subject codes to full names in Supabase.

Run:
    python3 stonybrook_cleanup.py --test   # show what would change, no writes
    python3 stonybrook_cleanup.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SUBJECT_NAMES = {
    "AAS":  "Asian and Asian American Studies",
    "ACC":  "Accounting",
    "ADV":  "Advertising",
    "AFH":  "Africana Studies - History",
    "AFS":  "Africana Studies",
    "ALQ":  "Arabic Language and Quran",
    "AMR":  "American Studies",
    "AMS":  "Applied Mathematics and Statistics",
    "ANT":  "Anthropology",
    "ARB":  "Arabic",
    "ARH":  "Art History",
    "ARS":  "Art Studio",
    "AST":  "Astronomy",
    "ATM":  "Atmospheric and Oceanic Sciences",
    "BCP":  "Biochemistry and Cell Biology",
    "BIO":  "Biology",
    "BME":  "Biomedical Engineering",
    "BUS":  "Business Management",
    "CAR":  "Classics and Ancient Mediterranean Studies",
    "CCS":  "Cultural Studies and Comparative Literature",
    "CEF":  "Civil Engineering",
    "CHE":  "Chemical Engineering",
    "CHI":  "Chinese",
    "CIV":  "Civil Engineering",
    "CLL":  "Comparative Literature",
    "CLT":  "Clinical Laboratory Technology",
    "CME":  "Civil and Mechanical Engineering",
    "COM":  "Communication",
    "CSE":  "Computer Science",
    "CWL":  "Creative Writing and Literature",
    "DAN":  "Dance",
    "DIA":  "Diagnostic Imaging and Sciences",
    "EAS":  "East Asian Studies",
    "EBH":  "Environmental and Business Humanities",
    "ECO":  "Economics",
    "EDP":  "Educational Psychology",
    "EEL":  "Electrical Engineering",
    "EEO":  "Electrical and Computer Engineering",
    "EGL":  "English",
    "ENS":  "Environmental Studies",
    "ENV":  "Environmental Studies",
    "ESE":  "Electrical and Software Engineering",
    "ESG":  "Engineering Science - General",
    "ESM":  "Earth and Space Sciences",
    "EST":  "Earth Sciences",
    "EUR":  "European Studies",
    "EXT":  "Extended University",
    "FLA":  "Foreign Languages",
    "FLM":  "Film",
    "FRN":  "French",
    "GEO":  "Geosciences",
    "GER":  "German",
    "GLI":  "Global Studies",
    "GRK":  "Greek",
    "GSS":  "Gender Studies",
    "HAD":  "Health Administration",
    "HAN":  "Honors - Anthropology",
    "HAT":  "Honors - Art History",
    "HBA":  "Honors - Business Administration",
    "HBH":  "Honors - Biology and Health",
    "HBM":  "Honors - Biomedical Sciences",
    "HBW":  "Honors - Business Writing",
    "HBY":  "Honors - Biology",
    "HIN":  "Hindi",
    "HIS":  "History",
    "HON":  "Honors College",
    "HRJ":  "Honors - Journalism",
    "HUF":  "Honors - French",
    "HUG":  "Honors - German",
    "HUI":  "Honors - Italian",
    "HUL":  "Honors - Linguistics",
    "HUR":  "Honors - Russian",
    "HWC":  "Honors - Writing and Rhetoric",
    "IAE":  "International and Area Studies",
    "INT":  "Interdisciplinary Studies",
    "ISE":  "Industrial and Systems Engineering",
    "ITL":  "Italian",
    "JDH":  "Judaic Studies - History",
    "JDS":  "Judaic Studies",
    "JPN":  "Japanese",
    "JRN":  "Journalism",
    "KOR":  "Korean",
    "KSW":  "Korean Studies and Writing",
    "LAN":  "Languages",
    "LAT":  "Latin",
    "LDR":  "Leadership Studies",
    "LHD":  "Liberal Studies - History and Diversity",
    "LHW":  "Liberal Studies - Humanities and Writing",
    "LIN":  "Linguistics",
    "MAE":  "Mechanical Engineering",
    "MAP":  "Mathematics and Applied Physics",
    "MAR":  "Marine Sciences",
    "MAT":  "Mathematics",
    "MDA":  "Media Arts",
    "MEC":  "Mechanical Engineering",
    "MSL":  "Military Science and Leadership",
    "MUS":  "Music",
    "MVL":  "Music - Voice and Lute",
    "NAI":  "Native American and Indigenous Studies",
    "PER":  "Persian",
    "PHI":  "Philosophy",
    "PHY":  "Physics",
    "POL":  "Political Science",
    "POR":  "Portuguese",
    "PSY":  "Psychology",
    "RLS":  "Religious Studies",
    "RUS":  "Russian",
    "SBU":  "Stony Brook University",
    "SCH":  "School of Health Technology and Management",
    "SCI":  "Science",
    "SKT":  "Sanskrit",
    "SLN":  "Slavic and East European Languages",
    "SOC":  "Sociology",
    "SPN":  "Spanish",
    "SSE":  "Social Sciences and Education",
    "SSP":  "Social Sciences and Policy",
    "SUS":  "Sustainability Studies",
    "THR":  "Theatre Arts",
    "TRK":  "Turkish",
    "TVW":  "Television and Writing",
    "UKR":  "Ukrainian",
    "VIP":  "Vertically Integrated Projects",
    "WAE":  "Writing and Rhetoric",
    "WRT":  "Writing",
    "WSE":  "Women's Studies and Engineering",
    "WST":  "Women's Studies",
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq(
        "name", "Stony Brook University"
    ).execute()
    if not res.data:
        print("ERROR: Stony Brook University not found in schools table")
        return
    school_id = res.data[0]["id"]
    print(f"School ID: {school_id}")

    res = supabase.table("programs").select("id, name").eq(
        "school_id", school_id
    ).execute()
    programs = res.data
    print(f"Found {len(programs)} programs\n")

    updated = 0
    skipped = 0
    unknown = []

    for prog in programs:
        old_name = prog["name"]
        new_name = SUBJECT_NAMES.get(old_name)

        if not new_name:
            unknown.append(old_name)
            skipped += 1
            continue

        if old_name == new_name:
            skipped += 1
            continue

        print(f"  {old_name:8s} → {new_name}")
        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(
                        {"name": new_name}
                    ).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"    ERROR: {e}")
                    else:
                        time.sleep(2 ** attempt)
            time.sleep(0.15)
        updated += 1

    print(f"\n{'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")

    if unknown:
        print(f"\nStill unknown ({len(unknown)}):")
        for code in sorted(unknown):
            print(f'  "{code}": "",')


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)