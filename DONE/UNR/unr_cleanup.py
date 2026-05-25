"""
University of Nevada, Reno — Program Name + Credential Cleanup
Updates abbreviated subject codes to full names and adds credentials.

Run:
    python3 unr_cleanup.py --test   # show what would change, no writes
    python3 unr_cleanup.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# Format: "CODE": ("Full Name", "Credential")
PROGRAMS = {
    "ACC":  ("Accounting",                                "BS"),
    "ACE":  ("Agricultural and Community Education",     "BS"),
    "AE":   ("Agricultural Engineering",                 "BE"),
    "AGSC": ("Agricultural Science",                     "BS"),
    "AM":   ("Applied Mathematics",                      "BS"),
    "ANTH": ("Anthropology",                             "BA"),
    "APST": ("Applied Statistics",                       "BS"),
    "ARA":  ("Arabic",                                   "BA"),
    "ART":  ("Art",                                      "BFA"),
    "AST":  ("Astronomy",                                "BS"),
    "ATMS": ("Atmospheric Sciences",                     "BS"),
    "BADM": ("Business Administration",                  "BS"),
    "BAN":  ("Business Analytics",                       "BS"),
    "BASQ": ("Basque Studies",                           "BA"),
    "BCH":  ("Biochemistry",                             "BS"),
    "BIOL": ("Biology",                                  "BS"),
    "BIOT": ("Biotechnology",                            "BS"),
    "BME":  ("Biomedical Engineering",                   "BE"),
    "BUS":  ("Business",                                 "BS"),
    "CAS":  ("Communication Studies",                    "BA"),
    "CEE":  ("Civil and Environmental Engineering",      "BE"),
    "CEP":  ("Counseling and Educational Psychology",    "BS"),
    "CH":   ("Chemical Engineering",                     "BE"),
    "CHE":  ("Chemical Engineering",                     "BE"),
    "CHEM": ("Chemistry",                                "BS"),
    "CHI":  ("Chinese",                                  "BA"),
    "CHS":  ("Community Health Sciences",                "BS"),
    "CMB":  ("Cell and Molecular Biology",               "BS"),
    "COM":  ("Communication",                            "BA"),
    "CPE":  ("Computer Engineering",                     "BE"),
    "CRJ":  ("Criminal Justice",                         "BS"),
    "CS":   ("Computer Science",                         "BS"),
    "CTL":  ("Curriculum, Teaching, and Learning",       "BS"),
    "DAN":  ("Dance",                                    "BFA"),
    "ECE":  ("Electrical and Computer Engineering",      "BE"),
    "ECON": ("Economics",                                "BA"),
    "EDEL": ("Elementary Education",                     "BS"),
    "EDES": ("Early Childhood Education",                "BS"),
    "EDRL": ("Reading and Literacy",                     "BS"),
    "EDRS": ("Research and Evaluation Methods",          "BS"),
    "EDSC": ("Secondary Education",                      "BS"),
    "EDSP": ("Special Education",                        "BS"),
    "EDU":  ("Education",                                "BS"),
    "EDUC": ("Education",                                "BS"),
    "EE":   ("Electrical Engineering",                   "BE"),
    "EMBA": ("Executive MBA",                            "MBA"),
    "ENG":  ("English",                                  "BA"),
    "ENGR": ("Engineering",                              "BE"),
    "ENT":  ("Entrepreneurship",                         "BS"),
    "ENV":  ("Environmental Studies",                    "BS"),
    "EPY":  ("Educational Psychology",                   "BS"),
    "ETS":  ("Educational Technology",                   "BS"),
    "FIL":  ("Film Studies",                             "BA"),
    "FIN":  ("Finance",                                  "BS"),
    "FREN": ("French",                                   "BA"),
    "GE":   ("General Engineering",                      "BE"),
    "GEOG": ("Geography",                                "BS"),
    "GEOL": ("Geology",                                  "BS"),
    "GER":  ("German",                                   "BA"),
    "GERO": ("Gerontology",                              "BS"),
    "GPH":  ("Geography",                                "BS"),
    "GRAD": ("Graduate Studies",                         ""),
    "GRC":  ("Graduate Certificate",                     ""),
    "GRI":  ("Graduate Interdisciplinary",               ""),
    "HDFS": ("Human Development and Family Studies",     "BS"),
    "HGPS": ("Human Geography and Planning Studies",     "BS"),
    "HIST": ("History",                                  "BA"),
    "HON":  ("Honors",                                   ""),
    "HP":   ("Health Physics",                           "BS"),
    "IMSE": ("Industrial and Manufacturing Engineering", "BE"),
    "IS":   ("Information Systems",                      "BS"),
    "ITAL": ("Italian",                                  "BA"),
    "ITLD": ("Instructional Technology and Learning Design", "BS"),
    "JOUR": ("Journalism",                               "BS"),
    "JPN":  ("Japanese",                                 "BA"),
    "JS":   ("Judicial Studies",                         "BS"),
    "KIN":  ("Kinesiology",                              "BS"),
    "MATH": ("Mathematics",                              "BS"),
    "ME":   ("Mechanical Engineering",                   "BE"),
    "MED":  ("Medicine",                                 ""),
    "MET":  ("Metallurgical Engineering",                "BE"),
    "MGT":  ("Management",                               "BS"),
    "MICR": ("Microbiology",                             "BS"),
    "MIL":  ("Military Science",                         ""),
    "MINE": ("Mining Engineering",                       "BE"),
    "MKT":  ("Marketing",                                "BS"),
    "MSE":  ("Materials Science and Engineering",        "BE"),
    "MUS":  ("Music",                                    "BM"),
    "MUSA": ("Applied Music",                            "BM"),
    "NGL":  ("Natural Gas and Liquids Engineering",      "BE"),
    "NRES": ("Natural Resources and Environmental Science", "BS"),
    "NS":   ("Naval Science",                            ""),
    "NURS": ("Nursing",                                  "BS"),
    "NUTR": ("Nutrition",                                "BS"),
    "NVTC": ("Nevada Technical Careers",                 ""),
    "ODAL": ("Organizational Development and Adult Learning", "BS"),
    "PAIT": ("Painting and Drawing",                     "BFA"),
    "PBH":  ("Public Health",                            "BS"),
    "PHAR": ("Pharmacy",                                 "PharmD"),
    "PHIL": ("Philosophy",                               "BA"),
    "PHYS": ("Physics",                                  "BS"),
    "PORT": ("Portuguese",                               "BA"),
    "PSC":  ("Political Science",                        "BA"),
    "PSY":  ("Psychology",                               "BA"),
    "REM":  ("Renewable Energy and Materials",           "BS"),
    "RST":  ("Recreation, Sport, and Tourism",           "BS"),
    "SBRM": ("Small Business and Rural Management",      "BS"),
    "SCI":  ("Science",                                  "BS"),
    "SCM":  ("Supply Chain Management",                  "BS"),
    "SOC":  ("Sociology",                                "BA"),
    "SPA":  ("Spanish",                                  "BA"),
    "SPAN": ("Spanish",                                  "BA"),
    "STAT": ("Statistics",                               "BS"),
    "SW":   ("Social Work",                              "BSW"),
    "THTR": ("Theatre",                                  "BFA"),
    "VM":   ("Veterinary Medicine",                      ""),
    "WLL":  ("World Languages and Literatures",          "BA"),
    "WMST": ("Women's Studies",                          "BA"),
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq(
        "name", "University of Nevada, Reno"
    ).execute()
    if not res.data:
        print("ERROR: University of Nevada, Reno not found in schools table")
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
        entry    = PROGRAMS.get(old_name)

        if not entry:
            unknown.append(old_name)
            skipped += 1
            continue

        new_name, credential = entry
        update = {}
        if old_name != new_name:
            update["name"] = new_name
        if credential is not None:
            update["credential"] = credential

        if not update:
            skipped += 1
            continue

        label = f"{old_name} → {new_name}" if old_name != new_name else old_name
        print(f"  {label:55s} [{credential}]")

        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(update).eq("id", prog["id"]).execute()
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
            print(f'  "{code}": ("", ""),')


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)