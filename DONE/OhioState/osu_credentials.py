"""
Credential Cleanup for Ohio State University

Run:
    python3 osu_credentials.py --test   # show changes, no writes
    python3 osu_credentials.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

OSU_CREDENTIALS = {
    "Academic Affairs":                         "",
    "Accounting and Management Info":           "BS",
    "Adv Computing Cntr Arts & Design":         "",
    "Aerospace Engineering":                    "BS",
    "African American & African Std":           "BA",
    "Agricul Envrmntl & Devlop Econ":           "BS",
    "Agricultural Comm, Ed & Ldrshp":           "BS",
    "Agricultural Communication":               "BS",
    "Agricultural Systems Mgmt":                "BS",
    "Agriscience Education":                    "BS",
    "Air Force Aerospace Studies":              "",
    "American Indian Studies":                  "BA",
    "American Sign Language":                   "",
    "Anatomy":                                  "BS",
    "Animal Sciences":                          "BS",
    "Anthropology":                             "BA",
    "Arabic":                                   "BA",
    "Architecture":                             "BArch",
    "Art":                                      "BFA",
    "Art Education":                            "BS",
    "Arts and Sciences":                        "",
    "Asian American Studies":                   "BA",
    "Astronomy":                                "BS",
    "Athletic Training":                        "BS",
    "Atmospheric Sciences":                     "BS",
    "Aviation":                                 "BS",
    "Biochemistry":                             "BS",
    "Bioethics":                                "BA",
    "Biological Chem & Pharmacology":           "BS",
    "Biology":                                  "BS",
    "Biomedical Engineering":                   "BS",
    "Biomedical Informatics":                   "BS",
    "Biomedical Science":                       "BS",
    "Biomedical Sciences Grad Prog":            "",
    "Biophysics":                               "BS",
    "Bosnian/Croatian/Serbian":                 "BA",
    "Bus Admin: Operat & Bus Analyt":           "BS",
    "Business Admin : Finance":                 "BS",
    "Business Admin : Mgmt & HR":               "BS",
    "Business Admin:Marketing & Log":           "BS",
    "Business Administration":                  "BS",
    "Cancer Biology and Genetics":              "BS",
    "Catalan":                                  "BA",
    "Center for Lang, Lit & Culture":           "",
    "Chemical and Biomolecular Eng":            "BS",
    "Chemical Physics":                         "BS",
    "Chemistry":                                "BS",
    "Chinese":                                  "BA",
    "City and Regional Planning":               "BS",
    "CIVICLL":                                  "",
    "Civil Engineering":                        "BS",
    "Classics":                                 "BA",
    "Clinical Research":                        "MS",
    "Communication":                            "BA",
    "Community Leadership":                     "BS",
    "Comparative Studies":                      "BA",
    "COMPEDU":                                  "",
    "Computer Science & Engineering":           "BS",
    "Construction Systems Mgmt":                "BS",
    "Consumer Sci: Con & Fam Fin Serv":         "BS",
    "Consumer Sci: Fashion & Retail":           "BS",
    "Consumer Sci: Hospitality Mgt":            "BS",
    "Consumer Sciences":                        "BS",
    "Ctr for Study & Teaching Writing":         "",
    "CYBRSEC":                                  "BS",
    "Czech":                                    "BA",
    "Dance":                                    "BFA",
    "Dental Hygiene":                           "BS",
    "Dentistry":                                "DDS",
    "Design":                                   "BFA",
    "Disability Studies":                       "BA",
    "DNE":                                      "",
    "Earth Sciences":                           "BS",
    "East Asian Languages and Lit":             "BA",
    "Economics":                                "BS",
    "Educ Sts: Counselor Education":            "MS",
    "Educ Sts: Cultural Foundations":           "MS",
    "Educ Sts: Education Psychology":           "MS",
    "Educ Sts: Educational Admin":              "MS",
    "Educ Sts: Educational Policy":             "MS",
    "Educ Sts: Higher Ed & Stdt Aff":           "MS",
    "Educ Sts: Learning Technologie":           "MS",
    "Educ Sts: Philo & Hist of Educ":           "MS",
    "Educ Sts: Qualitative Research":           "MS",
    "Educ Sts: Qunt Rsch Eval & Msrmt":         "MS",
    "Educ Sts: School Psychology":              "MS",
    "Educ Sts: Special Education":              "MS",
    "Educ Sts: Wkfrc Dvlpt & Educ":             "MS",
    "Education and Human Ecology":              "BS",
    "Education:Teaching & Learning":            "MS",
    "Educational Studies":                      "BS",
    "Electrical and Computer Eng":              "BS",
    "Engineering":                              "BS",
    "Engineering Education":                    "BS",
    "English":                                  "BA",
    "Entomology":                               "BS",
    "Environment & Natural Resource":           "BS",
    "Environmental Engineering":                "BS",
    "Environmental Science":                    "BS",
    "Ethnic Studies":                           "BA",
    "Evol, Ecology & Organismal Bio":           "BS",
    "Exploration":                              "",
    "Film Studies":                             "BA",
    "Food Science & Technology":                "BS",
    "Food, Agricul & Bio Engineer":             "BS",
    "Food, Agricul, & Enviro Sci":              "BS",
    "French":                                   "BA",
    "French and Italian":                       "BA",
    "General Education":                        "",
    "Geodetic Sciences MPS":                    "MS",
    "Geography":                                "BS",
    "German":                                   "BA",
    "Graduate School":                          "",
    "Greek":                                    "BA",
    "Health and Rehabilitation Sci":            "BS",
    "Health and Wellness":                      "",
    "Health Care Innovation":                   "MS",
    "Health Info Mgt & Systems":                "BS",
    "Hebrew":                                   "BA",
    "Hindi":                                    "BA",
    "History":                                  "BA",
    "History of Art":                           "BA",
    "Honors, University":                       "",
    "Horticulture and Crop Science":            "BS",
    "Human Dev and Family Science":             "BS",
    "Human Nutrition":                          "BS",
    "Industrial and Sys Engineering":           "BS",
    "Internal Medicine":                        "MD",
    "International Studies":                    "BA",
    "Islamic Studies":                          "BA",
    "Italian":                                  "BA",
    "Japanese":                                 "BA",
    "Jewish Studies":                           "BA",
    "Kinesiology":                              "BS",
    "Kinesiology: Health & Exercs Sci":         "BS",
    "Kinesiology:Physical Education":           "BS",
    "Kinesiology:Sprt, Ftns & Hlth Pr":         "BS",
    "Kinesiology:Spt Indsty Spt Mgt":           "BS",
    "Knowlton":                                 "",
    "Korean":                                   "BA",
    "Landscape Architecture":                   "BLA",
    "Latin":                                    "BA",
    "Law":                                      "JD",
    "Linguistics":                              "BA",
    "Master of Business Admin":                 "MBA",
    "Master of Dietetics & Nutritio":           "MS",
    "Materials Science and Engineer":           "BS",
    "Mathematics":                              "BS",
    "Meat Science":                             "BS",
    "Mechanical Engineering":                   "BS",
    "Medical Dietetics":                        "BS",
    "Medical Laboratory Science":               "BS",
    "Medicine, College of":                     "MD",
    "Medieval & Renaissance Studies":           "BA",
    "Microbial Infection & Immunity":           "BS",
    "Microbiology":                             "BS",
    "Military Science":                         "",
    "Modern Greek":                             "BA",
    "Molec, Cellular, Dvlpmtl Bio":             "BS",
    "Molecular Genetics":                       "BS",
    "Moving Image Production":                  "BFA",
    "Music":                                    "BM",
    "Naval Science":                            "",
    "Near Eastrn Lang and Cultures":            "BA",
    "Neurological Surgery":                     "MD",
    "Neurology":                                "MD",
    "Neuroscience Department":                  "BS",
    "Neuroscience Graduate Studies":            "",
    "NRO":                                      "",
    "Nuclear Engineering":                      "BS",
    "Nursing":                                  "BS",
    "Nursing Advancement":                      "BS",
    "Nursing Practice":                         "BS",
    "Occupational Therapy":                     "MS",
    "Ohio State Biochemistry Prg":              "BS",
    "Optometry":                                "OD",
    "Otolaryngology":                           "MD",
    "Pathology":                                "MD",
    "Pediatrics":                               "MD",
    "Pharmacy":                                 "PharmD",
    "Philosophy":                               "BA",
    "Physical Med & Rehabilitation":            "MD",
    "Physical Therapy":                         "DPT",
    "Physics":                                  "BS",
    "Physiology and Cell Biology":              "BS",
    "Plant Pathology":                          "BS",
    "Polish":                                   "BA",
    "Political Science":                        "BA",
    "Portuguese":                               "BA",
    "Psychiatry and Behavioral Heal":           "MD",
    "Psychology":                               "BS",
    "Pub Hlth: Biostatistics":                  "MPH",
    "Pub Hlth: Envirmtl Hlth Scis":             "MPH",
    "Pub Hlth: Epidemiology":                   "MPH",
    "Pub Hlth: Hlth Bhvr & Hlth Prom":          "MPH",
    "Pub Hlth: Hlth Srvcs Mgt & Plcy":          "MPH",
    "Public Affairs, John Glenn Sch":           "MPA",
    "Public Health":                            "MPH",
    "Quechua":                                  "BA",
    "Radiologic Sciences & Therapy":            "BS",
    "Radiology":                                "MD",
    "RADONC":                                   "MD",
    "Religious Studies":                        "BA",
    "Respiratory Therapy":                      "BS",
    "Romance Linguistics":                      "BA",
    "Romanian":                                 "BA",
    "Rural Sociology":                          "BS",
    "Russian":                                  "BA",
    "Scandinavian":                             "BA",
    "Slavic Languages & Literatures":           "BA",
    "Social Work":                              "BSW",
    "Sociology":                                "BA",
    "Somali":                                   "BA",
    "South Asia Studies":                       "BA",
    "Spanish":                                  "BA",
    "Speech and Hearing Science":               "BS",
    "Statistics":                               "BS",
    "Surgery":                                  "MD",
    "Swahili":                                  "BA",
    "Theatre":                                  "BFA",
    "TLCTE":                                    "",
    "TLED":                                     "",
    "TLIELP":                                   "",
    "TLISTEM":                                  "",
    "TLLLL":                                    "",
    "TLTED":                                    "",
    "Translational Data Analytics":             "MS",
    "Turkish":                                  "BA",
    "UKRAIN":                                   "BA",
    "Urdu":                                     "BA",
    "Veterinary Biosciences":                   "DVM",
    "Veterinary Clinical Sciences":             "DVM",
    "Veterinary Medicine":                      "DVM",
    "Veterinary Preventive Medicine":           "DVM",
    "Vision Science":                           "BS",
    "Welding Engineering":                      "BS",
    "Women's, Gender & Sexuality Sts":          "BA",
    "Yiddish":                                  "BA",
}


def update_school(school_name, credentials_map, test_mode=False):
    res = supabase.table("schools").select("id").eq("name", school_name).execute()
    if not res.data:
        print(f"  ERROR: {school_name} not found in DB")
        return
    school_id = res.data[0]["id"]

    res = supabase.table("programs").select("id, name, credential").eq(
        "school_id", school_id
    ).execute()
    programs = res.data
    print(f"\n{school_name} ({len(programs)} programs)")

    updated = skipped = 0
    unknown = []

    for prog in programs:
        name       = prog["name"]
        credential = credentials_map.get(name)

        if credential is None:
            unknown.append(name)
            skipped += 1
            continue

        if prog.get("credential") == credential:
            skipped += 1
            continue

        print(f"  {name:60s} [{credential}]")

        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(
                        {"credential": credential}
                    ).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"    ERROR: {e}")
                    else:
                        time.sleep(2 ** attempt)
            time.sleep(0.15)
        updated += 1

    prefix = "[TEST] " if test_mode else ""
    print(f"  {prefix}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"  Unknown ({len(unknown)}): {', '.join(sorted(unknown))}")


def main(test_mode=False):
    print("=== Credential Cleanup: Ohio State University ===")
    update_school("Ohio State University", OSU_CREDENTIALS, test_mode)
    print("\nDone!")


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)