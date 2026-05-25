"""
Phillips Community College of the University of Arkansas — Credential Cleanup
Run:
    python3 pccua_credentials.py --test
    python3 pccua_credentials.py
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
SCHOOL_ID   = "c7ef4130-445e-4d76-9222-3d916dfbf6d1"
SCHOOL_NAME = "Phillips Community College of the University of Arkansas"

PROGRAMS = {
    "Academic Skills":                      "",
    "Advanced Manufacturing Technology":    "AAS",
    "Agriculture, Food and Life Sciences":  "AS",
    "Behavioral Health":                    "AAS",
    "Biology":                              "AS",
    "Business Administration":              "AAS",
    "Business Management":                  "AAS",
    "CDL/Truck Driving":                    "Certificate",
    "Chemistry":                            "AS",
    "Computer Technology":                  "AAS",
    "Construction":                         "AAS",
    "Cosmetology":                          "Certificate",
    "Criminal Justice":                     "AAS",
    "Cyber Security":                       "AAS",
    "Drafting":                             "AAS",
    "Early Childhood Education":            "AAS",
    "Economics":                            "AA",
    "Education":                            "AA",
    "Emergency Medical Technician-Basic":   "Certificate",
    "Emergency Services Communication":     "AAS",
    "English":                              "AA",
    "Freshman Seminar":                     "",
    "General":                              "",
    "Geography":                            "AA",
    "Graphic Communications":               "AAS",
    "History":                              "AA",
    "Humanities":                           "AA",
    "Maintenance Mechanics Technology":     "AAS",
    "Mathematics":                          "AS",
    "Medical Laboratory Technology":        "AAS",
    "Medical Office Technology":            "AAS",
    "Medical Professions Education":        "AAS",
    "Music":                                "AA",
    "Network Technology":                   "AAS",
    "Nursing (ADN)":                        "ADN",
    "Nursing (PN)":                         "Certificate",
    "Nursing Assistant":                    "Certificate",
    "Philosophy":                           "AA",
    "Phlebotomy":                           "Certificate",
    "Physical Education":                   "AA",
    "Physics":                              "AS",
    "Political Science":                    "AA",
    "Psychology":                           "AA",
    "Sociology":                            "AA",
    "Spanish":                              "AA",
    "Speech":                               "AA",
    "Welding":                              "AAS",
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