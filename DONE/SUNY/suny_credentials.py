"""
SUNY — Program Cleanup: Full Names + Credentials
Updates both Stony Brook and University at Buffalo programs.

Run:
    python3 suny_cleanup.py --test   # show changes, no writes
    python3 suny_cleanup.py          # apply updates
"""

import os
import sys
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# ── Credential assignments ─────────────────────────────────────────────────────
# Format: "Program Name": "Credential"

STONY_BROOK_CREDENTIALS = {
    "Accounting":                           "BS",
    "Advertising":                          "BA",
    "Africana Studies":                     "BA",
    "Africana Studies - History":           "BA",
    "American Studies":                     "BA",
    "Anthropology":                         "BA",
    "Applied Mathematics and Statistics":   "BS",
    "Arabic":                               "BA",
    "Arabic Language and Quran":            "BA",
    "Art History":                          "BA",
    "Art Studio":                           "BFA",
    "Asian and Asian American Studies":     "BA",
    "Astronomy":                            "BS",
    "Atmospheric and Oceanic Sciences":     "BS",
    "Biochemistry and Cell Biology":        "BS",
    "Biology":                              "BS",
    "Biomedical Engineering":               "BE",
    "Business Management":                  "BS",
    "Chemical Engineering":                 "BE",
    "Chinese":                              "BA",
    "Civil Engineering":                    "BE",
    "Civil and Mechanical Engineering":     "BE",
    "Classics and Ancient Mediterranean Studies": "BA",
    "Clinical Laboratory Technology":       "BS",
    "Communication":                        "BA",
    "Comparative Literature":               "BA",
    "Computer Science":                     "BS",
    "Creative Writing and Literature":      "BA",
    "Cultural Studies and Comparative Literature": "BA",
    "Dance":                                "BFA",
    "Diagnostic Imaging and Sciences":      "BS",
    "Earth Sciences":                       "BS",
    "Earth and Space Sciences":             "BS",
    "East Asian Studies":                   "BA",
    "Economics":                            "BA",
    "Educational Psychology":               "BS",
    "Electrical Engineering":               "BE",
    "Electrical and Computer Engineering":  "BE",
    "Electrical and Software Engineering":  "BE",
    "Engineering Science - General":        "BE",
    "English":                              "BA",
    "Environmental Studies":                "BS",
    "Environmental and Business Humanities":"BA",
    "European Studies":                     "BA",
    "Extended University":                  "",
    "Film":                                 "BA",
    "Foreign Languages":                    "BA",
    "French":                               "BA",
    "Gender Studies":                       "BA",
    "Geosciences":                          "BS",
    "German":                               "BA",
    "Global Studies":                       "BA",
    "Greek":                                "BA",
    "Health Administration":                "BS",
    "Hindi":                                "BA",
    "History":                              "BA",
    "Honors College":                       "",
    "Honors - Anthropology":                "BA",
    "Honors - Art History":                 "BA",
    "Honors - Biology":                     "BS",
    "Honors - Biology and Health":          "BS",
    "Honors - Biomedical Sciences":         "BS",
    "Honors - Business Administration":     "BS",
    "Honors - Business Writing":            "BS",
    "Honors - French":                      "BA",
    "Honors - German":                      "BA",
    "Honors - Italian":                     "BA",
    "Honors - Journalism":                  "BA",
    "Honors - Linguistics":                 "BA",
    "Honors - Russian":                     "BA",
    "Honors - Writing and Rhetoric":        "BA",
    "Industrial and Systems Engineering":   "BE",
    "Interdisciplinary Studies":            "BA",
    "International and Area Studies":       "BA",
    "Italian":                              "BA",
    "Japanese":                             "BA",
    "Journalism":                           "BA",
    "Judaic Studies":                       "BA",
    "Judaic Studies - History":             "BA",
    "Korean":                               "BA",
    "Korean Studies and Writing":           "BA",
    "Languages":                            "BA",
    "Latin":                                "BA",
    "Leadership Studies":                   "BA",
    "Liberal Studies - History and Diversity": "BA",
    "Liberal Studies - Humanities and Writing": "BA",
    "Linguistics":                          "BA",
    "Marine Sciences":                      "BS",
    "Mathematics":                          "BS",
    "Mathematics and Applied Physics":      "BS",
    "Mechanical Engineering":               "BE",
    "Media Arts":                           "BA",
    "Military Science and Leadership":      "",
    "Music":                                "BM",
    "Music - Voice and Lute":               "BM",
    "Native American and Indigenous Studies": "BA",
    "Persian":                              "BA",
    "Philosophy":                           "BA",
    "Physics":                              "BS",
    "Political Science":                    "BA",
    "Portuguese":                           "BA",
    "Psychology":                           "BS",
    "Religious Studies":                    "BA",
    "Russian":                              "BA",
    "Sanskrit":                             "BA",
    "School of Health Technology and Management": "BS",
    "Science":                              "BS",
    "Slavic and East European Languages":   "BA",
    "Social Sciences and Education":        "BS",
    "Social Sciences and Policy":           "BA",
    "Sociology":                            "BA",
    "Spanish":                              "BA",
    "Stony Brook University":               "",
    "Sustainability Studies":               "BS",
    "Television and Writing":               "BA",
    "Theatre Arts":                         "BFA",
    "Turkish":                              "BA",
    "Ukrainian":                            "BA",
    "Vertically Integrated Projects":       "",
    "Women's Studies":                      "BA",
    "Women's Studies and Engineering":      "BS",
    "Writing":                              "BA",
    "Writing and Rhetoric":                 "BA",
}

# Buffalo: code → (full name, credential)
BUFFALO_PROGRAMS = {
    "AAS":  ("African American Studies",              "BA"),
    "AED":  ("Art Education",                         "BS"),
    "AI":   ("Artificial Intelligence",               "BS"),
    "AMS":  ("American Studies",                      "BA"),
    "APY":  ("Anthropology",                          "BA"),
    "ARC":  ("Architecture",                          "BArch"),
    "ARI":  ("Art",                                   "BFA"),
    "ART":  ("Art",                                   "BFA"),
    "AS":   ("Aerospace Studies",                     ""),
    "ASL":  ("American Sign Language",                "BA"),
    "BCH":  ("Biochemistry",                          "BS"),
    "BE":   ("Biomedical Engineering",                "BE"),
    "BIO":  ("Biology",                               "BS"),
    "BMI":  ("Biomedical Informatics",                "BS"),
    "BMS":  ("Biomedical Sciences",                   "BS"),
    "CDS":  ("Communication Disorders",               "BS"),
    "CE":   ("Civil Engineering",                     "BE"),
    "CEP":  ("Counseling and Educational Psychology", "BS"),
    "CHE":  ("Chemistry",                             "BS"),
    "CHI":  ("Chinese",                               "BA"),
    "CIE":  ("Computer and Information Engineering",  "BE"),
    "CL":   ("Classics",                              "BA"),
    "COL":  ("Comparative Literature",                "BA"),
    "COM":  ("Communication",                         "BA"),
    "CSE":  ("Computer Science and Engineering",      "BS"),
    "DAC":  ("Dance",                                 "BFA"),
    "DMS":  ("Digital Media Studies",                 "BA"),
    "EAS":  ("East Asian Studies",                    "BA"),
    "ECO":  ("Economics",                             "BA"),
    "EE":   ("Electrical Engineering",                "BE"),
    "ELI":  ("English Language Institute",            ""),
    "ELP":  ("Educational Leadership and Policy",     "BS"),
    "END":  ("Engineering",                           "BE"),
    "ENG":  ("English",                               "BA"),
    "ENS":  ("Environment and Sustainability",        "BS"),
    "ERT":  ("Exercise and Nutrition Sciences",       "BS"),
    "ES":   ("Engineering Science",                   "BE"),
    "EVS":  ("Environmental Studies",                 "BS"),
    "FR":   ("French",                                "BA"),
    "GEO":  ("Geography",                             "BS"),
    "GER":  ("German",                                "BA"),
    "GGS":  ("Gender and Sexuality Studies",          "BA"),
    "GR":   ("Greek",                                 "BA"),
    "GRE":  ("Greek",                                 "BA"),
    "HEB":  ("Hebrew",                                "BA"),
    "HIN":  ("Hindi",                                 "BA"),
    "HIS":  ("History",                               "BA"),
    "HMN":  ("Humanities",                            "BA"),
    "HON":  ("Honors",                                ""),
    "IDS":  ("Interdisciplinary Studies",             "BA"),
    "IE":   ("Industrial Engineering",                "BE"),
    "ITA":  ("Italian",                               "BA"),
    "JDS":  ("Judaic Studies",                        "BA"),
    "KOR":  ("Korean",                                "BA"),
    "LAI":  ("Learning and Instruction",              "BS"),
    "LAT":  ("Latin",                                 "BA"),
    "LIN":  ("Linguistics",                           "BA"),
    "LLS":  ("Latino/a Studies",                      "BA"),
    "MAE":  ("Mechanical and Aerospace Engineering",  "BE"),
    "MGF":  ("Management",                            "BS"),
    "MGS":  ("Management Science",                    "BS"),
    "MT":   ("Medical Technology",                    "BS"),
    "MTH":  ("Mathematics",                           "BS"),
    "MUS":  ("Music",                                 "BM"),
    "NMD":  ("New Media Design",                      "BFA"),
    "NRS":  ("Nursing",                               "BS"),
    "NTR":  ("Nutrition",                             "BS"),
    "OT":   ("Occupational Therapy",                  "BS"),
    "PAS":  ("Physician Assistant Studies",            "BS"),
    "PGY":  ("Pharmacology and Toxicology",           "BS"),
    "PHI":  ("Philosophy",                            "BA"),
    "PHY":  ("Physics",                               "BS"),
    "PSC":  ("Political Science",                     "BA"),
    "PSY":  ("Psychology",                            "BA"),
    "PUB":  ("Public Health",                         "BS"),
    "REC":  ("Recreation and Leisure Studies",        "BS"),
    "RLL":  ("Romance Languages and Literatures",     "BA"),
    "SOC":  ("Sociology",                             "BA"),
    "STA":  ("Statistics",                            "BS"),
    "SW":   ("Social Work",                           "BSW"),
    "UGC":  ("University General Curriculum",         ""),
}


def update_school(school_name, programs_map, use_tuples=False, test_mode=False):
    """
    programs_map: either {name: credential} or {code: (name, credential)}
    use_tuples: True for Buffalo (code → name+credential), False for SBU (name → credential)
    """
    res = supabase.table("schools").select("id").eq("name", school_name).execute()
    if not res.data:
        print(f"  ERROR: {school_name} not found")
        return

    school_id = res.data[0]["id"]
    res = supabase.table("programs").select("id, name").eq("school_id", school_id).execute()
    programs = res.data
    print(f"\n{school_name} ({len(programs)} programs)")

    updated = 0
    skipped = 0
    unknown = []

    for prog in programs:
        old_name = prog["name"]

        if use_tuples:
            # Buffalo: look up by code (old_name is still the code)
            entry = programs_map.get(old_name)
            if not entry:
                unknown.append(old_name)
                skipped += 1
                continue
            new_name, credential = entry
        else:
            # Stony Brook: old_name is already the full name
            new_name   = old_name
            credential = programs_map.get(old_name)
            if credential is None:
                unknown.append(old_name)
                skipped += 1
                continue

        update = {}
        if old_name != new_name:
            update["name"] = new_name
        if credential is not None:
            update["credential"] = credential

        if not update:
            skipped += 1
            continue

        label = f"{old_name} → {new_name}" if old_name != new_name else old_name
        print(f"  {label:50s} [{credential}]")

        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(update).eq("id", prog["id"]).execute()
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
    print("=== SUNY Program Cleanup: Names + Credentials ===\n")

    # Stony Brook — already has full names, just add credentials
    update_school(
        "Stony Brook University",
        STONY_BROOK_CREDENTIALS,
        use_tuples=False,
        test_mode=test_mode,
    )

    # Buffalo — codes → full names + credentials
    update_school(
        "University at Buffalo",
        BUFFALO_PROGRAMS,
        use_tuples=True,
        test_mode=test_mode,
    )

    print("\nDone!")


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)