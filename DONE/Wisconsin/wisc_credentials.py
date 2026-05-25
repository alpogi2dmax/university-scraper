"""
University of Wisconsin-Madison — Credential Cleanup
Maps each program to its specific degree abbreviation.
Patterned after berkeley_cleanup.py

Run:
    python3 uwmadison_credentials.py --test    # preview only
    python3 uwmadison_credentials.py           # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOL_ID = "9eedc374-dbf8-4694-ae4b-ef67106cf071"

# Format: "Program Name": "Credential"
PROGRAMS = {
    # Business
    "Accounting and Information Systems":       "BS",
    "Actuarial Science":                        "BS",
    "Finance, Investment and Banking":          "BS",
    "General Business":                         "BS",
    "Information Systems":                      "BS",
    "International Business":                   "BS",
    "Management and Human Resources":           "BS",
    "Marketing":                                "BS",
    "Operations and Technology Management":     "BS",
    "Real Estate and Urban Land Economics":     "BS",
    "Risk Management and Insurance":            "BS",

    # Engineering
    "Biological Systems Engineering":           "BS",
    "Biomedical Engineering":                   "BS",
    "Chemical and Biological Engineering":      "BS",
    "Civil and Environmental Engineering":      "BS",
    "Electrical and Computer Engineering":      "BS",
    "Engineering Mechanics and Aerospace Engineering": "BS",
    "Engineering Physics":                      "BS",
    "Engineering Professional Development":     "MS",
    "Geological Engineering":                   "BS",
    "Industrial and Systems Engineering":       "BS",
    "Materials Science and Engineering":        "BS",
    "Mechanical Engineering":                   "BS",
    "Nuclear Engineering":                      "BS",
    "Interdisciplinary Courses (Engineering)":  "BS",

    # Sciences
    "Anatomy":                                  "MS",
    "Anatomy & Physiology":                     "BS",
    "Astronomy":                                "BS",
    "Atmospheric and Oceanic Sciences":         "BS",
    "Biochemistry":                             "BS",
    "Biology":                                  "BS",
    "Biology Core Curriculum":                  "BS",
    "Biomolecular Chemistry":                   "PhD",
    "Botany":                                   "BS",
    "Cell and Regenerative Biology":            "PhD",
    "Chemistry":                                "BS",
    "Comparative Biosciences":                  "PhD",
    "Entomology":                               "MS",
    "Food Science":                             "BS",
    "Forest and Wildlife Ecology":              "BS",
    "Genetics":                                 "PhD",
    "Geoscience":                               "BS",
    "History of Science":                       "BS",
    "Integrated Science":                       "BS",
    "Mathematics":                              "BS",
    "Microbiology":                             "BS",
    "Molecular Biology":                        "PhD",
    "Molecular and Environmental Toxicology Center": "PhD",
    "Neuroscience":                             "BS",
    "Neuroscience Training Program":            "PhD",
    "Patho-Biological Sciences":                "PhD",
    "Pharmacology":                             "PhD",
    "Physics":                                  "BS",
    "Physiology":                               "PhD",
    "Plant Pathology":                          "MS",
    "Plant Science":                            "BS",
    "Science and Technology Studies":           "BS",
    "Soil Science":                             "BS",
    "Statistics":                               "BS",
    "Zoology":                                  "BS",

    # Health & Medicine
    "Anesthesiology":                           "MD",
    "Biomedical Sciences and Technologies":     "MS",
    "Biostatistics and Medical Informatics":    "MS",
    "Collaborative Nursing Program":            "BSN",
    "Communication Sciences and Disorders":     "MS",
    "Counseling Psychology":                    "PhD",
    "Dermatology":                              "MD",
    "Emergency Medicine":                       "MD",
    "Family Medicine":                          "MD",
    "Genetic Counselor Studies":                "MS",
    "Human Oncology":                           "MD",
    "Medical Genetics":                         "MS",
    "Medical History and Bioethics":            "MS",
    "Medical Microbiology and Immunology":      "PhD",
    "Medical Physics":                          "MS",
    "Medical Sciences - Medical School":        "MD",
    "Medical Sciences - Veterinary Medicine":   "DVM",
    "Medicine":                                 "MD",
    "Neurological Surgery":                     "MD",
    "Neurology":                                "MD",
    "Nursing":                                  "BSN",
    "Nutritional Sciences":                     "BS",
    "Obstetrics and Gynecology":                "MD",
    "Occupational Therapy (DEPARTMENT OF KINESIOLOGY)": "MS",
    "Oncology":                                 "MS",
    "Ophthalmology and Visual Sciences":        "MD",
    "Pathology and Laboratory Medicine":        "MD",
    "Pediatrics":                               "MD",
    "Pharmaceutical Sciences":                  "PhD",
    "Pharmacy":                                 "PharmD",
    "Pharmacy Practice":                        "PharmD",
    "Physical Therapy":                         "DPT",
    "Physician Assistant Program":              "MS",
    "Population Health Sciences":               "PhD",
    "Psychiatry":                               "MD",
    "Public Health":                            "MPH",
    "Radiology":                                "MD",
    "Rehabilitation Medicine":                  "MD",
    "Rehabilitation Psychology and Special Education": "MS",
    "Senior Medical Program":                   "MD",
    "Social and Administrative Pharmacy":       "PhD",
    "Surgery":                                  "MD",
    "Surgical Sciences":                        "PhD",
    "Urology":                                  "MD",

    # Agriculture & Environment
    "Agricultural and Applied Economics":       "BS",
    "Agroecology":                              "MS",
    "Animal Sciences":                          "BS",
    "Applied Biotechnology":                    "BS",
    "Dairy Science":                            "BS",
    "Environmental Studies - Gaylord Nelson Institute": "BS",
    "Farm and Industry Short Course":           "",
    "Interdisciplinary Courses (C A L S)":      "BS",

    # Arts & Humanities
    "African American Studies":                 "BA",
    "African Cultural Studies":                 "BA",
    "American Indian Studies":                  "BA",
    "Art Department":                           "BFA",
    "Art Education (Department of Art)":        "BS",
    "Art History":                              "BA",
    "Asian American Studies":                   "BA",
    "Asian Languages and Cultures":             "BA",
    "Asian Languages and Cultures: Languages":  "BA",
    "Chicana/o and Latina/o Studies":           "BA",
    "Classics":                                 "BA",
    "Communication Arts":                       "BA",
    "Comparative Literature":                   "BA",
    "Dance":                                    "BFA",
    "Design Studies":                           "BS",
    "English":                                  "BA",
    "English as a Second Language":             "MA",
    "Folklore Program":                         "MA",
    "French (French and Italian)":              "BA",
    "Gender and Womens Studies":                "BA",
    "Geography":                                "BS",
    "German":                                   "BA",
    "German, Nordic, and Slavic":               "BA",
    "Greek (Classics)":                         "BA",
    "Hebrew-Biblical":                          "BA",
    "Hebrew-Modern":                            "BA",
    "History":                                  "BA",
    "Integrated Arts":                          "BA",
    "Integrated Liberal Studies":               "BA",
    "Italian (French and Italian)":             "BA",
    "Jewish Studies":                           "BA",
    "Latin (Classics)":                         "BA",
    "Latin American, Caribbean, and Iberian Studies": "BA",
    "Legal Studies":                            "BA",
    "Life Sciences Communication":              "BS",
    "Linguistics":                              "BA",
    "Literature in Translation":                "BA",
    "Medieval Studies":                         "BA",
    "Music":                                    "BM",
    "Music-Performance":                        "BM",
    "Philosophy":                               "BA",
    "Political Science":                        "BA",
    "Portuguese (Spanish and Portuguese)":      "BA",
    "Psychology":                               "BS",
    "Religious Studies":                        "BA",
    "Scandinavian Studies":                     "BA",
    "Slavic (Slavic Languages)":                "BA",
    "Sociology":                                "BA",
    "Spanish (Spanish and Portuguese)":         "BA",
    "Theatre and Drama":                        "BA",
    "Journalism and Mass Communication":        "BS",

    # Education
    "Curriculum and Instruction":               "MS",
    "Educational Leadership and Policy Analysis": "PhD",
    "Educational Policy Studies":               "PhD",
    "Educational Psychology":                   "PhD",
    "Human Development and Family Studies":     "BS",
    "Kinesiology":                              "BS",
    "Landscape Architecture":                   "MLA",
    "Library and Information Studies":          "MS",
    "Rehabilitation Psychology and Special Education": "MS",
    "Interdisciplinary Courses (SOHE)":         "BS",

    # Social Sciences
    "Anthropology":                             "BA",
    "Civil Society and Community Studies":      "BS",
    "Community and Environmental Sociology":    "MS",
    "Consumer Science":                         "BS",
    "Economics":                                "BA",
    "International Academic Programs – Study Abroad": "",
    "International Studies":                    "BA",
    "Interdisciplinary Courses (L & S)":        "BA",
    "Public Affairs and Public Policy":         "MPA",
    "Social Work":                              "MSW",
    "Urban and Regional Planning":              "MUP",

    # Law
    "Law":                                      "JD",

    # Military / ROTC
    "Air Force Aerospace Studies":              "",
    "Military Science":                         "",
    "Naval Science":                            "",
}


def main(test_mode=False):
    res = supabase.table("programs").select("id, name, credential").eq(
        "school_id", SCHOOL_ID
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

        print(f"  {'[TEST] ' if test_mode else ''}UPDATE  {name:55s} → {credential or '(blank)'}")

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
        print(f"\nUnmapped programs ({len(unknown)}) — add to PROGRAMS dict:")
        for name in sorted(unknown):
            print(f'    "{name}": "",')


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)