"""
Bevill State Community College — Credential Cleanup
Maps each program to its credential (AA, AS, AAS, Certificate, etc.)

Run:
    python3 bscc_credentials.py --test    # preview only
    python3 bscc_credentials.py           # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOL_NAME = "Bevill State Community College"

# Format: "Program Name as stored in DB": "Credential"
# Community college credentials are typically:
#   AA  = Associate of Arts
#   AS  = Associate of Science
#   AAS = Associate of Applied Science
#   Certificate = Short-term certificate
#   "" = unknown / general
PROGRAMS = {
    # Matched from first run
    "Business":                             "AAS",
    "Child Development":                    "AAS",
    "Cosmetology":                          "Certificate",
    "Criminal Justice":                     "AAS",
    "Electrical Technology":                "AAS",
    "Paramedic":                            "Certificate",
    "Electronics Technology":               "AAS",
    "Mathematics":                          "AS",
    "Machine Tool Technology":              "AAS",
    "Nursing":                              "AAS",
    "Welding Technology":                   "AAS",
    "Surgical Technology":                  "AAS",

    # Unmapped — filled in
    "Accounting Technology":                            "AAS",
    "Advanced Engineering Design Technology":           "AAS",
    "Advanced Manufacturing Technology":                "AAS",
    "Air Conditioning & Refrigeration Technology":      "AAS",
    "Anthropology":                                     "AA",
    "Architectural Engineering Technology":             "AAS",
    "Astronomy":                                        "AS",
    "Automated Manufacturing Technology":               "AAS",
    "Automotive Service Excellence":                    "Certificate",
    "Barbering":                                        "Certificate",
    "Basic Study Skills":                               "",
    "Biology":                                          "AS",
    "Chemistry":                                        "AS",
    "Computerized Numerical Control":                   "Certificate",
    "Cosmetology Instructor Training":                  "Certificate",
    "Diesel Mechanics":                                 "AAS",
    "Economics":                                        "AA",
    "Electrical Systems Technology":                    "AAS",
    "Electromechanical Technology":                     "AAS",
    "Engineering":                                      "AS",
    "English":                                          "AA",
    "General":                                          "",
    "Geography":                                        "AA",
    "Geology":                                          "AS",
    "Health Education":                                 "AA",
    "History":                                          "AA",
    "Home Economics":                                   "AA",
    "Humanities":                                       "AA",
    "Industrial Electronics Technician/Manufacturing Engineering": "AAS",
    "Interdisciplinary Studies":                        "AA",
    "Management and Entrepreneurship":                  "AAS",
    "Mass Communications":                              "AA",
    "Medical Assisting Technology":                     "AAS",
    "Music":                                            "AA",
    "Music Ensemble":                                   "AA",
    "Music Performance":                                "AA",
    "Nursing (Nurse Assistant/Aide)":                   "Certificate",
    "Office Administration and Technology":             "AAS",
    "Orientation":                                      "",
    "Philosophy":                                       "AA",
    "Physical Education":                               "AA",
    "Physical Science":                                 "AS",
    "Physics":                                          "AS",
    "Political Science":                                "AA",
    "Psychology":                                       "AA",
    "Religion":                                         "AA",
    "Salon and Spa Management":                         "AAS",
    "Sociology":                                        "AA",
    "Spanish":                                          "AA",
    "Speech":                                           "AA",
    "Systems Information Technology":                   "AAS",
    "Theater Arts":                                     "AA",
    "Truck Driver Training":                            "Certificate",
    "Urban Forestry Technician":                        "AAS",
    "Vehicle Technology and Repair":                    "AAS",
    "Workplace Skills":                                 "",
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if not res.data:
        print(f"ERROR: '{SCHOOL_NAME}' not found in schools table")
        return
    school_id = res.data[0]["id"]
    print(f"School: {SCHOOL_NAME}")
    print(f"School ID: {school_id}")

    res = supabase.table("programs").select("id, name, credential").eq(
        "school_id", school_id
    ).execute()
    programs = res.data
    print(f"Found {len(programs)} programs\n")

    updated = 0
    skipped = 0
    unknown = []

    for prog in programs:
        prog_id    = prog["id"]
        name       = prog["name"]
        current    = prog.get("credential", "") or ""
        credential = PROGRAMS.get(name)

        if credential is None:
            unknown.append(name)
            skipped += 1
            continue

        if credential == current:
            skipped += 1
            continue

        print(f"  {'[TEST] ' if test_mode else ''}UPDATE  {name:50s} → {credential or '(blank)'}")

        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(
                        {"credential": credential}
                    ).eq("id", prog_id).execute()
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"    ERROR: {e}")
                    else:
                        time.sleep(2 ** attempt)
            time.sleep(0.1)

        updated += 1

    print(f"\n{'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped/unchanged: {skipped}")

    if unknown:
        print(f"\nUnmapped programs ({len(unknown)}) — add these to PROGRAMS dict:")
        for name in sorted(unknown):
            print(f'    "{name}": "",')


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)