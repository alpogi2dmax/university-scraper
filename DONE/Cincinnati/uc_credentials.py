"""
UC Cincinnati — Credential Cleanup
Maps each program to its specific degree abbreviation (BS, BA, MA, MBA, PhD, etc.)
Patterned after berkeley_cleanup.py

Run:
    python3 uc_credentials.py --test    # preview only
    python3 uc_credentials.py           # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOL_NAME = "University of Cincinnati"

# Format: "Program Name": "Credential"
PROGRAMS = {
    # Law
    "- Government":                     "JD",
    "- Individual Rights":              "JD",
    "- International":                  "JD",
    "- Law":                            "JD",
    "- Litigation":                     "JD",
    "- Perspective":                    "JD",
    "- Property":                       "JD",
    "- SPCL":                           "JD",
    "- Tax":                            "JD",
    "LAW - Bus,Comrcl & Labor":         "JD",

    # Nursing
    "Acceler Master's Nursing":         "MSN",
    "Adv Med Imaging Tech":             "MS",
    "Adv Nrs - Nurse Admin":            "MSN",
    "Adv Nrs - Nurse Anethesia":        "MSN",
    "Adv Nrs - Nurse Pract":            "MSN",
    "Adv Nrs - Parent Child":           "MSN",
    "Adv Nrs - Psychiatric":            "MSN",
    "Adv Nrs -Community Health":        "MSN",
    "Adv Nurse - Women":                "MSN",
    "Bacc Nursing":                     "BSN",
    "Doctorate of Nursing Prac":        "DNP",
    "Nursing Success":                  "BSN",
    "Nursing Technology":               "BS",
    "PhD in Nursing":                   "PhD",
    "Pre-Master's Nursing":             "MSN",

    # Engineering
    "Aero Engr & Engr Mechanic":        "BS",
    "Architectural Engineering":        "BS",
    "Architectural Technology":         "BS",
    "Biomedical Engineering":           "BS",
    "Chemical Engineering":             "BS",
    "Civil & Construction Eng":         "BS",
    "Civil Engineering":                "BS",
    "Computer EngTech":                 "BS",
    "Construction Management":          "BS",
    "Electrical & Comp Eng":            "BS",
    "Energy and Materials Eng":         "BS",
    "Engineering":                      "BS",
    "Engineering Education":            "PhD",
    "Engineering Fundamentals":         "BS",
    "Engineering Graduate Fund":        "MS",
    "Engineering Graphics Tech":        "BS",
    "Environmental Engineering":        "BS",
    "Industrial and Systems Eng":       "BS",
    "Manufacturing Eng Tech":           "BS",
    "Materials Engineering":            "BS",
    "Materials Science":                "MS",
    "Mechanical Eng Tech":              "BS",
    "Mechanical Engineering":           "BS",
    "Metallurgical Engineering":        "BS",

    # Business
    "Accounting":                       "BS",
    "Business Admin":                   "MBA",
    "Business Analytics":               "MS",
    "Business Applications Tech":       "BS",
    "Business Info Technology":         "BS",
    "Business Law":                     "BS",
    "Entrepreneurship/Fam Bus":         "BS",
    "Finance":                          "BS",
    "Information Systems":              "BS",
    "Insurance & Risk Mgmt":            "BS",
    "Insurance and Finance Mgt.":       "BS",
    "International Business":           "BS",
    "Lindner Professional Exp":         "BS",
    "Management":                       "BS",
    "Marketing":                        "BS",
    "Operations Management":            "MS",
    "Org Leadship/Human Resour":        "MS",
    "Organizational Leadership":        "MS",
    "Real Estate":                      "BS",
    "Sport Administration":             "MS",
    "Sports Management":                "BS",
    "Supply Chain Mgt Tech":            "BS",

    # Health Sciences
    "Allied Health":                    "BS",
    "Anatomy":                          "MS",
    "Athletic Training":                "MS",
    "Biomedical Informatics":           "MS",
    "Biomedical Research Tech":         "BS",
    "Biostat and Data Sciences":        "MS",
    "Biostats & Epidemiology":          "MS",
    "Blood Tr Med":                     "MS",
    "Cell & Molecular Biology":         "PhD",
    "Cellular Therapies":               "MS",
    "Clinical Data Science":            "MS",
    "Clinical Research":                "MS",
    "Comm Sciences Disorders":          "MS",
    "Dental Hygiene":                   "BS",
    "Developmental Biology":            "PhD",
    "Emergency Medical Services":       "AS",
    "Env & Indust Hyg":                 "MS",
    "Environmental Health":             "BS",
    "Expanded Func Dental Aux":         "AS",
    "Genetic Counseling":               "MS",
    "Graduate Medicine Intd":           "MD",
    "Health Care Coordination":         "BS",
    "Health Care Management":           "MS",
    "Health Education":                 "MS",
    "Health Equity":                    "MS",
    "Health Info Mgt":                  "BS",
    "Health Informatics":               "MS",
    "Health Sciences":                  "BS",
    "Health, Fit & Leisure Stds":       "BS",
    "Healthcare Administration":        "MHA",
    "Healthcare Support Tech":          "AS",
    "Immunobiology":                    "PhD",
    "Immunology":                       "MS",
    "Medical Assistant":                "AS",
    "Medical Assisting":                "AS",
    "Medical Lab Science":              "BS",
    "Medical Laboratory Tech":          "AS",
    "Medical Physics":                  "MS",
    "Medical Sciences":                 "MS",
    "Molec, Biochm, Micro, Immu":       "PhD",
    "Molec, Cell & Biochm Phrm":        "PhD",
    "Molecular & Cell Phys":            "PhD",
    "Narrative Medicine":               "MS",
    "Neuroscience":                     "PhD",
    "Nutrition Sciences":               "MS",
    "Occ Safety & Ergonomics":          "MS",
    "Occupational Medicine":            "MS",
    "Occupational Therapy":             "MS",
    "Pathobio & Molecu Medi":           "PhD",
    "Physical Therapist Asst":          "AS",
    "Physical Therapy":                 "DPT",
    "Physician Sci Trng Prog":          "MD",
    "Public Health":                    "MPH",
    "Radiation Science":                "BS",
    "Radiation Therapy Tec":            "BS",
    "Radiologic Imaging Tech":          "AS",
    "Radiologic Technology":            "BS",
    "Respiratory Care":                 "AS",
    "Respiratory Therapy":              "BS",
    "Rural Population Health":          "MS",
    "Substance Abuse Counsel":          "MS",
    "Surgical Technician":              "AS",
    "Toxicology":                       "MS",
    "Veterinary Technology":            "AS",

    # Pharmacy
    "Pharm Practice":                   "PharmD",
    "Pharm-Admin Science":              "PhD",
    "Pharmaceutical Drug Dev":          "MS",
    "Pharmaceutical Sciences":          "PhD",
    "Pharmacogenomics":                 "MS",
    "Pharmacy Leadership":              "MS",
    "Pharmacy-Biolog Science":          "PharmD",
    "Pharmacy-Health Care Sys":         "PharmD",
    "Pharmacy-Interdisc":               "PharmD",
    "Pharmacy-Pharmaceutics":           "PharmD",
    "Pharmacy-Profl Experien":          "PharmD",
    "Pharmacy-Therapeutics":            "PharmD",

    # Architecture & Design
    "Arch, Engr and Constructn":        "BS",
    "Architecture":                     "MArch",
    "Architecture & Inter Dsgn":        "BS",
    "Communication Design":             "BS",
    "Design":                           "BFA",
    "Dsn, Arch, Art & Planning":        "BS",
    "Fashion Design":                   "BS",
    "Industrial Design":                "BS",
    "Interior Design":                  "BS",
    "Landscape Architecture":           "MLA",
    "Planning":                         "MS",

    # Arts & Humanities
    "Africana Studies":                 "BA",
    "American Sign Language":           "BA",
    "Appalachian and Rural Std":        "BA",
    "Applied Media Comm":               "BA",
    "Arabic Langs & Culture":           "BA",
    "Art Education":                    "BA",
    "Art History":                      "MA",
    "Arts Administration":              "MA",
    "Asian Studies":                    "BA",
    "Cabinet & Furn Making":            "AAS",
    "Catholic Studies":                 "BA",
    "Chinese":                          "BA",
    "Classics":                         "BA",
    "Commercial Music Prod":            "BM",
    "Communication":                    "BA",
    "Culinary Arts":                    "AAS",
    "Dance":                            "BFA",
    "Digital Media":                    "BA",
    "Digital Media Collaborativ":       "BA",
    "Disability Studies":               "BA",
    "Dramatic Performance":             "BFA",
    "Electronic Media":                 "BA",
    "Electronic Media Tech":            "AS",
    "English":                          "BA",
    "English - British Lit":            "MA",
    "English - Comparative Lit":        "MA",
    "English as a Second Lang":         "MA",
    "European Studies":                 "BA",
    "Film & Media Studies":             "BA",
    "French":                           "BA",
    "Games and Animation":              "BS",
    "Geography":                        "BS",
    "Geology":                          "BS",
    "German":                           "BA",
    "Graphic Comm Design":              "BS",
    "Greek":                            "BA",
    "Hebrew Studies":                   "BA",
    "History":                          "MA",
    "Humanities":                       "BA",
    "Irish":                            "BA",
    "Italian":                          "BA",
    "Japanese Lang & Cult":             "BA",
    "Journalism":                       "BS",
    "Judaic Studies":                   "BA",
    "Latin":                            "BA",
    "Latin American Studies":           "BA",
    "Literacy & Sec Lang Stds":         "MA",
    "Media Production":                 "BS",
    "Middle Eastern Studies":           "BA",
    "Musical Theater":                  "BFA",
    "Natural Science":                  "BS",
    "Philosophy":                       "BA",
    "Photography":                      "BFA",
    "Political Science":                "BA",
    "Professional Writing":             "BA",
    "Psychology":                       "BS",
    "Religious Studies":                "BA",
    "Romance & Arabic LangLit":         "BA",
    "Romance Lang & Lit":               "BA",
    "Russian":                          "BA",
    "School of World Lang & Cu":        "BA",
    "Second Lang Acquisition":          "MA",
    "Signed Lang Interpreting":         "BS",
    "Social Justice":                   "BA",
    "Social Science":                   "BA",
    "Social Work":                      "MSW",
    "Sociology":                        "BA",
    "Spanish":                          "BA",
    "Swahili":                          "BA",
    "Theater Production":               "BFA",
    "Women Gndr Sexl":                  "BA",

    # Music (CCM)
    "Bassoon":                          "BM",
    "CCM Studies":                      "BM",
    "Chamber Music":                    "MM",
    "Clarinet":                         "BM",
    "Comp/Mclgy/Theory":                "MM",
    "Conducting":                       "MM",
    "Double Bass":                      "BM",
    "Ensemble":                         "MM",
    "Euphonium":                        "BM",
    "Fine Arts - Art":                  "BFA",
    "Fine Arts - Music":                "BM",
    "Flute":                            "BM",
    "French Horn":                      "BM",
    "Guitar":                           "BM",
    "Harp":                             "BM",
    "Harpsichord":                      "BM",
    "Jazz & Comm Music Prod":           "BM",
    "Jazz Double Bass":                 "BM",
    "Jazz Guitar":                      "BM",
    "Jazz Percussion":                  "BM",
    "Jazz Piano":                       "BM",
    "Jazz Saxophone":                   "BM",
    "Jazz Studies":                     "BM",
    "Jazz Trombone":                    "BM",
    "Jazz Trumpet":                     "BM",
    "Jazz Vibraphone":                  "BM",
    "Jazz Violin":                      "BM",
    "Jazz Voice":                       "BM",
    "Keyboard Studies":                 "BM",
    "Music":                            "BM",
    "Music Composition":                "BM",
    "Music Education":                  "BM",
    "Music History":                    "MM",
    "Music Literature":                 "MM",
    "Music Theory":                     "MM",
    "Musical Theater":                  "BM",
    "Oboe":                             "BM",
    "Opera":                            "MM",
    "Organ":                            "BM",
    "Percussion":                       "BM",
    "Performance Studies":              "MM",
    "Piano":                            "BM",
    "Saxophone":                        "BM",
    "Station Engr":                     "BS",
    "Trombone":                         "BM",
    "Trumpet":                          "BM",
    "Tuba":                             "BM",
    "Viola":                            "BM",
    "Violin":                           "BM",
    "Violoncello":                      "BM",
    "Voice":                            "BM",

    # Education
    "Counseling":                       "MEd",
    "Curriculum & Instruction":         "MEd",
    "Early Childhood Education":        "BS",
    "Economic Education":               "MEd",
    "Educational Leadership":           "EdD",
    "Educational Studies":              "BA",
    "Elementary Education":             "BS",
    "Human Dev & Comm Engage":          "BS",
    "Instructional Desgn & Tech":       "MEd",
    "Interdisc Health Ed":              "BS",
    "Middle Childhood Education":       "BS",
    "Reading":                          "MEd",
    "School Psychology":                "PhD",
    "Secondary Education":              "BS",
    "Special Education":                "BS",
    "Teaching Science":                 "MEd",
    "Urban Ed Leadership":              "EdD",

    # Criminal Justice & Public Safety
    "Criminal Justice":                 "BS",
    "Criminal Justice Tech":            "AS",
    "Fire Science":                     "AS",

    # Technology & IT
    "Aviation Technology":              "BS",
    "Biological Sciences":              "BS",
    "Chemistry":                        "BS",
    "Computer Science":                 "BS",
    "Computer Systems Support":         "AS",
    "Data Science":                     "BS",
    "Electronic Technology":            "AS",
    "Electronic Trades Tech":           "AS",
    "Environmental Studies":            "BS",
    "Exercise Science":                 "BS",
    "Information Technology":           "BS",
    "Mathematical Sciences":            "BS",
    "Physics":                          "BS",
    "Statistics":                       "MS",
    "Sustainability":                   "BS",
    "Welding Technology":               "AS",

    # Misc / Admin
    "Air Force ROTC":                   "",
    "Anthropology":                     "BA",
    "Cooperative Education":            "",
    "Horticulture":                     "BS",
    "Honors":                           "",
    "Honors Plus":                      "",
    "Hospitality Management":           "BS",
    "Human Soc Servs Tech":             "AS",
    "Interdisciplinary":                "",
    "Internship":                       "",
    "Military Science":                 "",
    "Multidisc":                        "",
    "Office Admin Technology":          "AS",
    "Paralegal Studies":                "AS",
    "Professional Development":         "",
    "Professional Seminar":             "",
    "Research":                         "",
    "Serv Lng & Civic Eng":             "",
    "Transition and Access Pgm":        "",
    "Urban Admin & Urban Studs":        "MCP",
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if not res.data:
        print(f"ERROR: '{SCHOOL_NAME}' not found")
        return
    school_id = res.data[0]["id"]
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
        print(f"\nUnmapped programs ({len(unknown)}) — add to PROGRAMS dict:")
        for name in sorted(unknown):
            print(f'    "{name}": "",')


if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)