"""
Community College of Aurora — Credential Cleanup
Run:
    python3 cca_credentials.py --test
    python3 cca_credentials.py
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
SCHOOL_ID   = "f2cdf832-e76e-4d7e-8da5-46471a9bf015"
SCHOOL_NAME = "Community College of Aurora"

PROGRAMS = {
    "Academic Achievement":             "",
    "Accounting":                       "AAS",
    "American Sign Language (ASL)":     "Certificate",
    "Anthropology":                     "AA",
    "Arch Eng/Construction Mgmt":       "AAS",
    "Art, Design, Jewelry and Photography": "AAS",
    "Astronomy":                        "AS",
    "Auto Service Technology":          "AAS",
    "Behavior Health":                  "AAS",
    "Biology":                          "AS",
    "Business":                         "AAS",
    "Business Technology":              "AAS",
    "Chemistry":                        "AS",
    "Communication":                    "AA",
    "Computer Assisted Drafting":       "AAS",
    "Computer Information Systems":     "AAS",
    "Computer Networking Technology":   "AAS",
    "Computer Science":                 "AS",
    "Computer Web Based":               "AAS",
    "Counseling":                       "",
    "Criminal Justice":                 "AAS",
    "Diesel Power Mechanics":           "AAS",
    "Early Childhood Education":        "AAS",
    "Economics":                        "AA",
    "Education":                        "AA",
    "Emergency Medical Services":       "Certificate",
    "Engineering":                      "AS",
    "Engineering Graphics Tech":        "AAS",
    "English":                          "AA",
    "English as a Second Language":     "Certificate",
    "Ethnic Studies":                   "AA",
    "Film and Video Media":             "AAS",
    "Finance":                          "AAS",
    "Fire Science Technology":          "AAS",
    "Geography":                        "AA",
    "Geology":                          "AS",
    "German":                           "AA",
    "Health Professional":              "AAS",
    "Health Wellness Education":        "AAS",
    "History":                          "AA",
    "Humanities":                       "AA",
    "Law Enforcement Academy":          "Certificate",
    "Literature":                       "AA",
    "Management":                       "AAS",
    "Marketing":                        "AAS",
    "Mathematics":                      "AS",
    "Multimedia & Graphic Design":      "AAS",
    "Music":                            "AA",
    "Nurse Aide":                       "Certificate",
    "Nursing":                          "AAS",
    "Occupational Safety Technician":   "AAS",
    "Paralegal":                        "AAS",
    "Philosophy":                       "AA",
    "Physical Education":               "AA",
    "Physics":                          "AS",
    "Political Science":                "AA",
    "Psychiatric Technician":           "AAS",
    "Psychology":                       "AA",
    "Real Estate":                      "Certificate",
    "Science":                          "AS",
    "Social Work":                      "AA",
    "Sociology":                        "AA",
    "Spanish":                          "AA",
    "Theatre":                          "AA",
    "Translation and Interpretation":   "Certificate",
    "Women and Gender Studies":         "AA",
}


def main(test_mode=False):
    res      = supabase.table("programs").select("id, name, credential").eq("school_id", SCHOOL_ID).execute()
    programs = res.data
    print(f"{SCHOOL_NAME} — {len(programs)} programs\n")

    updated, skipped, unknown = 0, 0, []
    for prog in programs:
        name       = prog["name"]
        current    = prog.get("credential") or ""
        credential = PROGRAMS.get(name)
        if credential is None:
            unknown.append(name); skipped += 1; continue
        if credential == current:
            skipped += 1; continue
        print(f"  {'[TEST] ' if test_mode else ''}UPDATE  {name:50s} → {credential or '(blank)'}")
        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update({"credential": credential}).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2: print(f"    ERROR: {e}")
                    else: time.sleep(2 ** attempt)
            time.sleep(0.1)
        updated += 1

    print(f"\n{'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"\nUnmapped ({len(unknown)}):")
        for n in sorted(unknown): print(f'    "{n}": "",')

if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)