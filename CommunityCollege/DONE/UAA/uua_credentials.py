"""
University of Alaska Anchorage — Credential Cleanup
Run:
    python3 uaa_credentials.py --test
    python3 uaa_credentials.py
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
SCHOOL_ID   = "68919d3d-8c72-423f-b46a-d996774a335e"
SCHOOL_NAME = "University of Alaska Anchorage"

PROGRAMS = {
    "Accounting":                               "BS",
    "Aerospace Science ROTC":                   "",
    "Agriculture":                              "AS",
    "Air Traffic Control":                      "AAS",
    "Alaska Native Studies":                    "BA",
    "American Sign Language":                   "Certificate",
    "Anthropology":                             "BA",
    "Architectural &​ Engineering Technology":  "AAS",
    "Arctic Engineering":                       "MS",
    "Art":                                      "BFA",
    "Astronomy":                                "AS",
    "Automotive/​Diesel Technology":            "AAS",
    "Aviation Maintenance Technology":          "AAS",
    "Aviation Tech/​Professional Piloting":     "AAS",
    "Aviation Technology/​Administration/​Management": "BS",
    "Biology":                                  "BS",
    "Biomedical Program-​WWAMI":               "MD",
    "Business &​ Data Analytics":              "MS",
    "Business Administration":                  "BBA",
    "Chemistry":                                "BS",
    "Civic Engagement &​ Learning":            "",
    "Civil Engineering":                        "BS",
    "College of Health Interprofessional":      "",
    "Communication":                            "BA",
    "Communication Sciences &​ Disorders":     "MS",
    "Community Education":                      "",
    "Computer &​ Networking Technology":       "AAS",
    "Computer Information &​ Office Systems":  "AAS",
    "Computer Science":                         "BS",
    "Computer Science &​ Computer Engineering": "BS",
    "Computer Systems Engineering":             "BS",
    "Construction Management":                  "BS",
    "Creative Writing &​ Literary Arts":       "MFA",
    "Culinary Arts":                            "AAS",
    "Dance":                                    "BA",
    "Dental Hygiene":                           "BS",
    "Diagnostic Medical Sonography":            "AAS",
    "Dietetics &​ Nutrition":                  "BS",
    "Economics":                                "BA",
    "ED: Early Childhood":                      "MEd",
    "ED: Educational Development &​ Leadership": "EdD",
    "ED: Elementary Education":                 "MEd",
    "ED: Engaged Leadership":                   "MEd",
    "ED: Foundations":                          "MEd",
    "ED: Indigenizing Education":               "MEd",
    "ED: Reading &​ Literacy":                 "MEd",
    "ED: Research":                             "MEd",
    "ED: Secondary Education":                  "MEd",
    "ED: Special Education":                    "MEd",
    "ED: Teaching &​ Learning":               "MEd",
    "Electrical Engineering":                   "BS",
    "Electronics Technology":                   "AAS",
    "Emergency Medical Technology":             "AAS",
    "Engineering":                              "BS",
    "Engineering &​ Science Management":       "MS",
    "Engineering Science":                      "BS",
    "English":                                  "BA",
    "English as an Additional Language":        "Certificate",
    "Environmental Studies":                    "BS",
    "Fire Science":                             "AAS",
    "French":                                   "BA",
    "Geographic Information Systems":           "Certificate",
    "Geography":                                "BA",
    "Geology":                                  "BS",
    "Geomatics":                                "BS",
    "German":                                   "BA",
    "Health":                                   "BS",
    "Health Care Assisting":                    "Certificate",
    "Health Science":                           "BS",
    "History":                                  "BA",
    "Honors":                                   "",
    "Hospitality Administration":               "BS",
    "Human Services":                           "BS",
    "Humanities":                               "BA",
    "Industrial Technology":                    "AAS",
    "International Studies":                    "BA",
    "Japanese":                                 "BA",
    "Journalism &​ Public Communications":     "BS",
    "Justice":                                  "BS",
    "Kinesiology":                              "BS",
    "Languages":                                "BA",
    "Legal Studies":                            "AAS",
    "Liberal Studies Social Science":           "BA",
    "Library Science":                          "Certificate",
    "Linguistics":                              "BA",
    "Logistics":                                "BS",
    "Logistics Operations":                     "AAS",
    "Marine Technology":                        "AAS",
    "Mathematics":                              "BS",
    "Mechanical Engineering":                   "BS",
    "Medical Assisting":                        "AAS",
    "Medical Lab Technology":                   "AAS",
    "Medicine Doctorate-​WWAMI":               "MD",
    "Microbiology":                             "BS",
    "Military Science":                         "",
    "Music":                                    "BM",
    "Nondestructive Testing Technology":        "AAS",
    "Nursing":                                  "BSN",
    "Nursing Science":                          "BSN",
    "Nursing Science Graduate":                 "MSN",
    "Occupational Safety &​ Health":           "BS",
    "Paramedical Technology":                   "AAS",
    "Petroleum Technology":                     "AAS",
    "Pharmacy Technology":                      "AAS",
    "Philosophy":                               "BA",
    "Physical Education &​ Recreation":        "BS",
    "Physical Therapist Assistant":             "AAS",
    "Physics":                                  "BS",
    "Political Science":                        "BA",
    "Preparatory English":                      "",
    "Process Technology":                       "AAS",
    "Project Management":                       "Certificate",
    "Psychology":                               "BS",
    "Public Administration":                    "MPA",
    "Radiologic Technology":                    "AAS",
    "Refrigeration &​ Heating":               "AAS",
    "Renewable Energy":                         "AAS",
    "Russian":                                  "BA",
    "Social Work":                              "BSW",
    "Sociology":                                "BA",
    "Spanish":                                  "BA",
    "Statistics":                               "BS",
    "Surgical Technology":                      "AAS",
    "Technology":                               "AAS",
    "Theatre":                                  "BA",
    "Undergraduate Research &​ Scholarship":   "",
    "University Studies":                       "AA",
    "Veterinary Assisting":                     "Certificate",
    "Veterinary Technology":                    "AAS",
    "Vocational Education":                     "",
    "Welding Technology":                       "AAS",
    "Women's &​ Gender Studies":               "BA",
    "Writing":                                  "BA",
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