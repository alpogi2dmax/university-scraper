"""
University of South Dakota — Program Name Cleanup
Updates abbreviated subject codes to full names in Supabase.

Run:
    python3 usd_cleanup.py --test   # show what would change, no writes
    python3 usd_cleanup.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SUBJECT_NAMES = {
    "ACP":   "Academic and Career Planning",
    "ACCT":  "Accounting",
    "ANAT":  "Anatomy",
    "ANTH":  "Anthropology",
    "ARAB":  "Arabic",
    "ART":   "Art",
    "ARTD":  "Art and Design",
    "ASTR":  "Astronomy",
    "BADM":  "Business Administration",
    "BIOC":  "Biochemistry",
    "BIOL":  "Biology",
    "BME":   "Biomedical Engineering",
    "BUS":   "Business",
    "CHEM":  "Chemistry",
    "CHIN":  "Chinese",
    "CIS":   "Computer Information Systems",
    "CJUS":  "Criminal Justice",
    "CMST":  "Communication Studies",
    "COMM":  "Communication",
    "COMP":  "Computer Science",
    "COUN":  "Counseling",
    "CS":    "Computer Science",
    "CSC":   "Computer Science",
    "DCOM":  "Digital Communications",
    "DHYG":  "Dental Hygiene",
    "DSCI":  "Data Science",
    "ECON":  "Economics",
    "EDUC":  "Education",
    "EE":    "Electrical Engineering",
    "ELED":  "Elementary Education",
    "ENGL":  "English",
    "ENGR":  "Engineering",
    "ENTR":  "Entrepreneurship",
    "ENVS":  "Environmental Studies",
    "ESS":   "Earth Science and Sustainability",
    "ESCI":  "Earth Sciences",
    "FINE":  "Fine Arts",
    "FIN":   "Finance",
    "FREN":  "French",
    "GEOG":  "Geography",
    "GEOL":  "Geology",
    "GER":   "German",
    "GRAD":  "Graduate Studies",
    "HDFS":  "Human Development and Family Studies",
    "HEAL":  "Health",
    "HIST":  "History",
    "HLTH":  "Health",
    "HONR":  "Honors",
    "HRM":   "Human Resource Management",
    "HSAD":  "Health Services Administration",
    "HSC":   "Health Sciences",
    "ID":    "Interior Design",
    "IDEA":  "Interdisciplinary Studies",
    "INDS":  "Interdisciplinary Studies",
    "INTL":  "International Studies",
    "IS":    "Information Systems",
    "ISCI":  "Integrated Science",
    "JOUR":  "Journalism",
    "KSM":   "Kinesiology and Sport Management",
    "LAKL":  "Lakota Language",
    "LATN":  "Latin",
    "LATI":  "Latin",
    "LAW":   "Law",
    "LEAD":  "Leadership",
    "LING":  "Linguistics",
    "MATH":  "Mathematics",
    "MBA":   "Business Administration",
    "MCOM":  "Mass Communication",
    "MGT":   "Management",
    "MICR":  "Microbiology",
    "MIS":   "Management Information Systems",
    "MKTG":  "Marketing",
    "MLS":   "Medical Laboratory Science",
    "MSE":   "Materials Science and Engineering",
    "MSL":   "Military Science and Leadership",
    "MSLS":  "Military Science and Leadership Studies",
    "MUS":   "Music",
    "NATV":  "Native American Studies",
    "NURS":  "Nursing",
    "NUTR":  "Nutrition",
    "OT":    "Occupational Therapy",
    "PA":    "Physician Assistant Studies",
    "PE":    "Physical Education",
    "PHGY":  "Physiology",
    "PHIL":  "Philosophy",
    "PHYS":  "Physics",
    "POLS":  "Political Science",
    "PORT":  "Portuguese",
    "PSYC":  "Psychology",
    "PT":    "Physical Therapy",
    "PUBH":  "Public Health",
    "READ":  "Reading",
    "RELG":  "Religion",
    "RUSS":  "Russian",
    "SEED":  "Secondary Education",
    "SIGN":  "Sign Language",
    "SOC":   "Sociology",
    "SOCW":  "Social Work",
    "SPAN":  "Spanish",
    "SPED":  "Special Education",
    "STAT":  "Statistics",
    "SUST":  "Sustainability",
    "SW":    "Social Work",
    "THEA":  "Theatre",
    "UHON":  "University Honors",
    "UNIV":  "University Studies",
    "USD":   "University of South Dakota",
    "WGSS":  "Women's and Gender Studies",
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq(
        "name", "University of South Dakota"
    ).execute()
    if not res.data:
        print("ERROR: University of South Dakota not found in schools table")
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

        print(f"  {old_name:10s} → {new_name}")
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