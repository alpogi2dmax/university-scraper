"""
Credential Cleanup — CWI, Kauai Community College, Manhattan Area Technical College
Run:
    python3 credentials_cwi_kauai_matc.py --test
    python3 credentials_cwi_kauai_matc.py
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOLS = [
    {
        "id":   "4491d775-e1d3-48f7-aee7-2a038c15a504",
        "name": "College of Western Idaho",
        "programs": {
            "Accounting":                                       "AAS",
            "Administrative Specialist":                        "Certificate",
            "Advanced Mechatronics Engineering Technology":     "AAS",
            "Agriculture":                                      "AS",
            "Anthropology":                                     "AA",
            "Applied Technology and Apprenticeship":            "Certificate",
            "Art":                                              "AA",
            "Artificial Intelligence and Cloud Computing":      "AAS",
            "Automotive Technology":                            "AAS",
            "Biology":                                          "AS",
            "Biotechnology":                                    "AAS",
            "Bookkeeping and Accounting":                       "Certificate",
            "Business":                                         "AAS",
            "Chemistry":                                        "AS",
            "Cisco Networking and Security Technologies":       "Certificate",
            "Cloud, Security, and System Administration":       "AAS",
            "Collision Repair Technology":                      "AAS",
            "Communication":                                    "AA",
            "Computer Science":                                 "AS",
            "Computer Support Specialist":                      "AAS",
            "Connecting with Ideas":                            "",
            "Criminal Justice":                                 "AAS",
            "Cybersecurity":                                    "AAS",
            "Dental Assisting":                                 "Certificate",
            "Drafting Technology":                              "AAS",
            "Early Childhood Education":                        "AAS",
            "Economics":                                        "AA",
            "Education":                                        "AA",
            "Engineering":                                      "AS",
            "English":                                          "AA",
            "English as a Second Language":                     "Certificate",
            "Environmental Sciences":                           "AS",
            "Exercise Science -​ Academics":                   "AS",
            "Exercise Science -​ Activities":                  "AS",
            "Fermentation Science":                             "AAS",
            "Film Studies":                                     "AA",
            "Finance":                                          "AAS",
            "Fire Service":                                     "AAS",
            "French":                                           "AA",
            "Game Development and Esports Management":          "AAS",
            "Geographic Information Systems":                   "Certificate",
            "Geography":                                        "AA",
            "Geology":                                          "AS",
            "Geosciences":                                      "AS",
            "Health Science":                                   "AS",
            "Heavy Equipment Technician":                       "AAS",
            "Heavy-​Duty Truck Technician":                    "AAS",
            "History":                                          "AA",
            "Honors":                                           "",
            "Horticulture Technology":                          "AAS",
            "Humanities":                                       "AA",
            "Japanese":                                         "AA",
            "Law Enforcement":                                  "AAS",
            "Machine Tool Technology":                          "AAS",
            "Management":                                       "AAS",
            "Marketing Communications":                         "AAS",
            "Materials Science":                                "AS",
            "Mathematics":                                      "AS",
            "Medical Administrative Support":                   "Certificate",
            "Medical Assistant":                                "AAS",
            "Microbiological, Molecular, and Biomedical Sciences": "AS",
            "Military Science and Leadership/​Army ROTC":      "",
            "Music":                                            "AA",
            "Nursing, Practical":                               "Certificate",
            "Nursing, Registered":                              "AAS",
            "Occupational Therapy Assistant":                   "AAS",
            "Philosophy":                                       "AA",
            "Photography, Digital":                             "AAS",
            "Physical Therapist Assistant":                     "AAS",
            "Physics":                                          "AS",
            "Political Science":                                "AA",
            "Powersports and Small Engine Repair Technology":   "AAS",
            "Psychology":                                       "AA",
            "Science -​ Interdisciplinary":                    "AS",
            "Semiconductor Manufacturing Technology":           "AAS",
            "Sign Language, American":                          "Certificate",
            "Social Work":                                      "AA",
            "Sociology":                                        "AA",
            "Software Development":                             "AAS",
            "Spanish":                                          "AA",
            "Surgical First Assistant":                         "Certificate",
            "Surgical Technology":                              "AAS",
            "Theatre Arts":                                     "AA",
            "Unmanned Aerial Systems":                          "AAS",
            "Welding and Metals Fabrication":                   "AAS",
        },
    },
    {
        "id":   "d8cfc958-5c62-40d8-a903-69f4340a7851",
        "name": "Kauai Community College",
        "programs": {
            "Accounting":                                           "AAS",
            "Agriculture":                                          "AS",
            "Anthropology":                                         "AA",
            "Architectural, Engineering, and CAD Technologies":     "AAS",
            "Art":                                                  "AA",
            "Astronomy":                                            "AS",
            "Automotive Mechanics Technology":                      "AAS",
            "Biology":                                              "AS",
            "Blueprint":                                            "Certificate",
            "Botany":                                               "AS",
            "Business":                                             "AAS",
            "Business Law":                                         "AA",
            "Carpentry":                                            "AAS",
            "Chemistry":                                            "AS",
            "Creative Media":                                       "AAS",
            "Culinary Arts":                                        "AAS",
            "Early Childhood Education":                            "AAS",
            "Earth Sciences":                                       "AS",
            "Economics":                                            "AA",
            "Electrical & Computer Engineering":                    "AS",
            "Electrical Installation and Maintenance Technology":   "AAS",
            "Electronics":                                          "AAS",
            "English":                                              "AA",
            "English Language Institute":                           "Certificate",
            "Entrepreneurship":                                     "Certificate",
            "Facilities Engineering Technology":                    "AAS",
            "Geographic Information Systems":                       "Certificate",
            "Hawaiian":                                             "AA",
            "Hawaiian Studies":                                     "AA",
            "Health":                                               "AA",
            "Health, Physical Education, and Recreation":           "AA",
            "History":                                              "AA",
            "Hospitality and Tourism":                              "AAS",
            "Human Development and Family Studies":                 "AA",
            "Information and Computer Sciences":                    "AS",
            "Interdisciplinary Studies":                            "AA",
            "Japanese Language and Literature":                     "AA",
            "Linguistics":                                          "AA",
            "Management":                                           "AAS",
            "Marine Science":                                       "AS",
            "Marketing":                                            "AAS",
            "Mathematics":                                          "AS",
            "Medical Assisting":                                    "AAS",
            "Microbiology":                                         "AS",
            "Music":                                                "AA",
            "Nursing":                                              "AAS",
            "Oceanography":                                         "AS",
            "Philosophy":                                           "AA",
            "Physics":                                              "AS",
            "Physiology":                                           "AS",
            "Political Science":                                    "AA",
            "Psychology":                                           "AA",
            "Public Health":                                        "AA",
            "Quantitative Methods":                                 "AA",
            "Religion":                                             "AA",
            "Science":                                              "AS",
            "Social Science":                                       "AA",
            "Sociology":                                            "AA",
            "Spanish":                                              "AA",
            "Speech":                                               "AA",
            "Sustainable Science Management":                       "AAS",
            "Theatre":                                              "AA",
            "Welding":                                              "AAS",
            "Zoology":                                              "AS",
        },
    },
    {
        "id":   "9e1aa7c5-b984-417c-a85c-c0fb71d8ab47",
        "name": "Manhattan Area Technical College",
        "programs": {
            "Automotive Technology":                "AAS",
            "Business":                             "AAS",
            "Computer Support Specialist":          "AAS",
            "Construction Technology":              "AAS",
            "Electric Power and Distribution":      "AAS",
            "Employability":                        "Certificate",
            "General Education":                    "AA",
            "Heating, Ventilation, and Air Conditioning": "AAS",
        },
    },
]


def update_school(school, test_mode):
    school_id   = school["id"]
    school_name = school["name"]
    programs_map = school["programs"]

    res      = supabase.table("programs").select("id, name, credential").eq("school_id", school_id).execute()
    programs = res.data
    print(f"\n{'='*60}")
    print(f"{school_name} — {len(programs)} programs")
    print(f"{'='*60}")

    updated, skipped, unknown = 0, 0, []
    for prog in programs:
        name       = prog["name"]
        current    = prog.get("credential") or ""
        credential = programs_map.get(name)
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

    print(f"\n  {'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"\n  Unmapped ({len(unknown)}):")
        for n in sorted(unknown): print(f'      "{n}": "",')


def main(test_mode=False):
    for school in SCHOOLS:
        update_school(school, test_mode)


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)