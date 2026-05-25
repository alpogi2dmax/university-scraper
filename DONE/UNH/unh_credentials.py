"""
Credential Cleanup for:
  - University of New Hampshire
  - University of New Mexico

Run:
    python3 credentials_unh_unm.py --test   # show changes, no writes
    python3 credentials_unh_unm.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])


# ── University of New Hampshire ────────────────────────────────────────────────

UNH_CREDENTIALS = {
    "Accounting":                                           "BS",
    "Administration":                                       "",
    "Aerospace Studies":                                    "",
    "Agriculture & Food Systems":                           "BS",
    "American Sign Language":                               "",
    "American Studies":                                     "BA",
    "Analytics":                                            "BS",
    "Animal Sciences":                                      "BS",
    "Anthropology":                                         "BA",
    "Applied Animal Science":                               "BS",
    "Applied Studies":                                      "BS",
    "Arabic":                                               "BA",
    "Art History":                                          "BA",
    "Arts & Culture":                                       "BA",
    "Arts/History & Studio":                                "BA",
    "Behavioral Science":                                   "BS",
    "Biochemistry, Molecular & Cellular Biology":           "BS",
    "Biological Science":                                   "BS",
    "Biology":                                              "BS",
    "Biomedical Science":                                   "BS",
    "Biotechnology":                                        "BS",
    "Business":                                             "BS",
    "Chemical Engineering & Bioengineering":                "BS",
    "Chemistry":                                            "BS",
    "Chinese":                                              "BA",
    "Civil & Environmental Engineering":                    "BS",
    "Classics":                                             "BA",
    "College of Liberal Arts":                              "",
    "Communication":                                        "BA",
    "Communication Arts":                                   "BA",
    "Communication Sciences & Disorders":                   "BS",
    "Community & Environmental Planning":                   "BS",
    "Computer Science":                                     "BS",
    "Computer/Information Tech":                            "BS",
    "Computing Technology":                                 "BS",
    "Criminal Justice":                                     "BS",
    "Critical Thinking":                                    "",
    "Data Analytics":                                       "BS",
    "Decision Sciences":                                    "BS",
    "Earth Sciences":                                       "BS",
    "EcoGastronomy":                                        "BS",
    "Economics":                                            "BS",
    "Education":                                            "BS",
    "Electrical & Computer Engineering":                    "BS",
    "Engineering Technology":                               "BS",
    "English":                                              "BA",
    "English/Speakers of Other Languages":                  "",
    "Entrepreneurship":                                     "BS",
    "Exchange":                                             "",
    "Exercise Science":                                     "BS",
    "Finance":                                              "BS",
    "Fire Service Administration":                          "BS",
    "French":                                               "BA",
    "Genetics":                                             "BS",
    "Geography":                                            "BS",
    "German":                                               "BA",
    "Gerontology":                                          "BS",
    "Global Conflict and Human Security":                   "BS",
    "Greek":                                                "BA",
    "Health & Human Services":                              "BS",
    "Health and Physical Education":                        "BS",
    "Health Care":                                          "BS",
    "Health Management & Policy":                           "BS",
    "Health Sciences":                                      "BS",
    "History":                                              "BA",
    "Homeland Security":                                    "BS",
    "Honors":                                               "",
    "Hospitality Management":                               "BS",
    "Hotel, Restaurant, Travel":                            "BS",
    "Human Development & Family Studies":                   "BS",
    "Human Resource Management":                            "BS",
    "Human Services":                                       "BS",
    "Humanities":                                           "BA",
    "Information Technology":                               "BS",
    "Instructional Studies":                                "MS",
    "Integrated Applied Mathematics":                       "BS",
    "Intercollege":                                         "",
    "Interdisciplinary Studies":                            "BA",
    "International Affairs":                                "BA",
    "Italian":                                              "BA",
    "Justice Studies":                                      "BS",
    "Kinesiology":                                          "BS",
    "Languages, Literatures & Cultures":                    "BA",
    "Latin":                                                "BA",
    "Leadership":                                           "BS",
    "Life Sciences & Agriculture":                          "BS",
    "Lifetime Activity Program":                            "",
    "Linguistics":                                          "BA",
    "Management":                                           "BS",
    "Marine Sciences":                                      "BS",
    "Marine, Estuarine and Freshwater Biology":             "BS",
    "Marketing":                                            "BS",
    "Materials Science":                                    "BS",
    "Mathematics":                                          "BS",
    "Mathematics & Statistics":                             "BS",
    "Mechanical Engineering":                               "BS",
    "Military Science":                                     "",
    "Music":                                                "BM",
    "Music Education":                                      "BM",
    "Native American Indigenous Studies":                   "BA",
    "Natural Resources":                                    "BS",
    "Neuropsychology":                                      "BS",
    "Neuroscience and Behavior":                            "BS",
    "Nursing":                                              "BS",
    "Nutrition":                                            "BS",
    "Occupational Therapy":                                 "MS",
    "Ocean Engineering":                                    "BS",
    "Operations Management":                                "BS",
    "Outdoor Education":                                    "BS",
    "Paul College Business & Economics":                    "",
    "Philosophy":                                           "BA",
    "Physics":                                              "BS",
    "Political Science":                                    "BA",
    "Politics and Society":                                 "BA",
    "Professional and Technical Communication":             "BS",
    "Project Management":                                   "BS",
    "Psychology":                                           "BS",
    "Public Administration":                                "MPA",
    "Public Policy":                                        "BS",
    "Recreation Management & Policy":                       "BS",
    "Religious Studies":                                    "BA",
    "Russian":                                              "BA",
    "Science":                                              "",
    "Sign Language Interpreting":                           "BS",
    "Social Science":                                       "BA",
    "Social Work":                                          "BSW",
    "Sociology":                                            "BA",
    "Spanish":                                              "BA",
    "Speech Language Assistant":                            "BS",
    "Sports Management & Leadership":                       "BS",
    "Supply Chain Management":                              "BS",
    "Sustainability":                                       "BS",
    "Technology":                                           "BS",
    "Theatre & Dance":                                      "BFA",
    "Tourism Planning & Development":                       "BS",
    "TSAS Thompson School Applied Science":                 "",
    "UNHM Independent Study":                               "",
    "UNHM Special Topics":                                  "",
    "Veterinary Technology":                                "BS",
    "Women's and Gender Studies":                           "BA",
    "Zoology":                                              "BS",
}

# ── University of New Mexico ───────────────────────────────────────────────────

UNM_CREDENTIALS = {
    "Accounting":                                                       "BS",
    "Africana Studies":                                                 "BA",
    "Air Force Aerospace Studies":                                      "",
    "American Studies":                                                 "BA",
    "Anesthesiologist Assistant":                                       "MS",
    "Anthropology":                                                     "BA",
    "Applied Music":                                                    "",
    "Arabic":                                                           "BA",
    "Architecture":                                                     "BArch",
    "Art Education":                                                    "BS",
    "Art History":                                                      "BA",
    "Art Studio":                                                       "BFA",
    "Arts & Sciences":                                                  "",
    "Arts & Sciences Cooperative Education Program":                    "",
    "Arts Leadership & Business":                                       "BA",
    "Astronomy":                                                        "BS",
    "Athletic Training":                                                "BS",
    "Biochemistry":                                                     "BS",
    "Biology":                                                          "BS",
    "Biomedical Engineering":                                           "BS",
    "Biomedical Sciences":                                              "BS",
    "Business Administration":                                          "BS",
    "Business Computer & Information Systems":                          "BS",
    "Chemical & Biological Engineering":                                "BS",
    "Chemistry":                                                        "BS",
    "Chicana & Chicano Studies":                                        "BA",
    "Chinese":                                                          "BA",
    "Civil Engineering":                                                "BS",
    "Classics":                                                         "BA",
    "Clinical Science":                                                 "BS",
    "Communication":                                                    "BA",
    "Communication & Journalism":                                       "BA",
    "Community & Regional Planning":                                    "BS",
    "Community Engaged Learning & Research":                            "",
    "Comparative Literature":                                           "BA",
    "Computer Science":                                                 "BS",
    "Counselor Education":                                              "MS",
    "Criminal Justice":                                                 "BS",
    "Dance":                                                            "BFA",
    "Dental Hygiene":                                                   "BS",
    "Early Childhood Education":                                        "BS",
    "Earth & Planetary Sciences":                                       "BS",
    "Economics":                                                        "BS",
    "Education":                                                        "BS",
    "Educational Leadership":                                           "MS",
    "Educational Media/Library Sciences":                               "MLIS",
    "Educational Psychology":                                           "MS",
    "Electrical and Computer Engineering":                              "BS",
    "Emergency Medicine":                                               "MD",
    "Engineering":                                                      "BS",
    "Engineering Coop Education Program":                               "",
    "English":                                                          "BA",
    "Entrepreneurship":                                                 "BS",
    "Environmental Science":                                            "BS",
    "Family & Child Studies":                                           "BS",
    "Family Studies":                                                   "BS",
    "Film & Digital Media Arts":                                        "BFA",
    "Fine Art":                                                         "BFA",
    "First Year Experience":                                            "",
    "for test use only":                                                "",
    "French":                                                           "BA",
    "Geography & Environmental Studies":                                "BS",
    "Geology":                                                          "BS",
    "German":                                                           "BA",
    "Global & National Security":                                       "BS",
    "Greek":                                                            "BA",
    "Health Careers Health Information":                                "BS",
    "Health Careers Health Sciences":                                   "BS",
    "Health Education":                                                 "BS",
    "Health Science":                                                   "BS",
    "Health, Medicine & Human Values":                                  "BA",
    "History":                                                          "BA",
    "Honors":                                                           "",
    "Human Services":                                                   "BS",
    "Information & Digital Literacy":                                   "",
    "International Student Exchange Program":                           "",
    "International Studies":                                            "BA",
    "Interprofessional Education Program":                              "",
    "Italian":                                                          "BA",
    "Japanese":                                                         "BA",
    "Landscape Architecture":                                           "BLA",
    "Language, Literacy &  Sociocultural Studies":                      "MS",
    "Latin":                                                            "BA",
    "Latin American Studies":                                           "BA",
    "Law":                                                              "JD",
    "Liberal Arts & Integrative Studies":                               "BA",
    "Linguistics":                                                      "BA",
    "Management":                                                       "BS",
    "Marketing":                                                        "BS",
    "Math, Science, & Education Technology":                            "BS",
    "Mathematics":                                                      "BS",
    "Mechanical Engineering":                                           "BS",
    "Medical Laboratory":                                               "BS",
    "Medical Laboratory Technology":                                    "BS",
    "Medical Physics":                                                  "MS",
    "Medieval Studies":                                                 "BA",
    "Military Science & Leadership":                                    "",
    "Modern Language":                                                  "BA",
    "Museum Studies":                                                   "MS",
    "Music":                                                            "BM",
    "Music Education":                                                  "BM",
    "Nanoscience and Microsystems EngineeringNanoscience and Microsystems Engineering": "BS",
    "Native American Studies":                                          "BA",
    "Natural Science":                                                  "BS",
    "Navajo":                                                           "BA",
    "Naval Science":                                                    "",
    "NMNC-Nursing":                                                     "BS",
    "Nuclear Engineering":                                              "BS",
    "Nuclear Medicine":                                                 "BS",
    "Nursing":                                                          "BS",
    "Nutrition":                                                        "BS",
    "Occupational Therapy":                                             "MS",
    "Organization, Information, & Learning Sciences":                   "MS",
    "Peace Studies":                                                    "BA",
    "Pharmacy":                                                         "PharmD",
    "Philosophy":                                                       "BA",
    "Physical Education (Non-Professional)":                            "",
    "Physical Education (Professional)":                                "BS",
    "Physical Therapy":                                                 "DPT",
    "Physician Assistant Studies":                                      "MS",
    "Physics":                                                          "BS",
    "Political Science":                                                "BA",
    "Portuguese":                                                       "BA",
    "Psychology":                                                       "BS",
    "Public Administration":                                            "MPA",
    "Public Health":                                                    "MPH",
    "Public Policy":                                                    "BS",
    "Radiologic Sciences":                                              "BS",
    "Religion":                                                         "BA",
    "Russian":                                                          "BA",
    "Signed Language Interpreting":                                     "BS",
    "Social Work":                                                      "BSW",
    "Sociology":                                                        "BA",
    "Spanish":                                                          "BA",
    "Special Education":                                                "BS",
    "Speech & Hearing Sciences":                                        "BS",
    "Statistics":                                                       "BS",
    "Sustainability Studies":                                           "BA",
    "Swahili":                                                          "BA",
    "Theatre":                                                          "BFA",
    "University Studies":                                               "",
    "Water Resources":                                                  "BS",
    "Women, Gender, & Sexuality Studies":                               "BA",
}


# ── Shared update logic ────────────────────────────────────────────────────────

def update_school(school_name, credentials_map, test_mode=False):
    res = supabase.table("schools").select("id").eq("name", school_name).execute()
    if not res.data:
        print(f"\n  ERROR: {school_name} not found in DB")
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
    print("=== Credential Cleanup: UNH + UNM ===")
    update_school("University of New Hampshire", UNH_CREDENTIALS, test_mode)
    update_school("University of New Mexico",    UNM_CREDENTIALS, test_mode)
    print("\nDone!")


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)