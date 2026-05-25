"""
WVU — Program Name Cleanup (Complete Map)
Updates abbreviated subject codes to full names in Supabase.

Run:
    python3 wvu_cleanup.py --test   # show what would change, no writes
    python3 wvu_cleanup.py          # apply updates
"""

import os
import sys
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SUBJECT_NAMES = {
    "A&VS":  "Animal and Veterinary Sciences",
    "ACE":   "Agricultural and Extension Education",
    "ACCT":  "Accounting",
    "ADPR":  "Advertising and Public Relations",
    "ADRC":  "Addiction Counseling",
    "ADV":   "Advertising",
    "AEM":   "Agricultural and Environmental Management",
    "AFCS":  "African and African American Studies",
    "AGBI":  "Agricultural and Environmental Education",
    "AGEE":  "Agricultural and Environmental Education",
    "AGRL":  "Agriculture",
    "AGRN":  "Agronomy",
    "ANES":  "Anesthesiology",
    "ANNU":  "Annuity",
    "ANPH":  "Animal Physiology",
    "ANPR":  "Animal Production",
    "ANTH":  "Anthropology",
    "ARBC":  "Arabic",
    "ARE":   "Agricultural and Resource Economics",
    "ARCH":  "Architecture",
    "ARHS":  "Art History",
    "ART":   "Art",
    "ASP":   "Applied Social Policy",
    "ASTR":  "Astronomy",
    "AT":    "Athletic Training",
    "ATTR":  "Athletic Training",
    "BCOR":  "Business Core",
    "BIOC":  "Biochemistry",
    "BIOM":  "Biomedical Sciences",
    "BIOL":  "Biology",
    "BLAW":  "Business Law",
    "BMEG":  "Biomedical Engineering",
    "BMM":   "Biomedical Marketing Management",
    "BSN":   "Nursing",
    "BUDA":  "Business Data Analytics",
    "BUSA":  "Business Administration",
    "C&I":   "Curriculum and Instruction",
    "CAHS":  "College of Applied Human Sciences",
    "CDFS":  "Child Development and Family Studies",
    "CE":    "Civil Engineering",
    "CHE":   "Chemical Engineering",
    "CHEM":  "Chemistry",
    "CHPR":  "Community Health Promotion",
    "CHIN":  "Chinese",
    "CLAS":  "Classics",
    "CLCS":  "Classics",
    "CLED":  "Counseling and Leadership Education",
    "COMM":  "Communication Studies",
    "COUN":  "Counseling",
    "CPE":   "Computer Engineering",
    "CRIM":  "Criminology",
    "CS":    "Computer Science",
    "CSAD":  "Communication Sciences and Disorders",
    "CSEE":  "Computer Science and Electrical Engineering",
    "CYBE":  "Cybersecurity",
    "CYBR":  "Cybersecurity",
    "DANC":  "Dance",
    "DISB":  "Disability Studies",
    "DMC":   "Digital Media and Communications",
    "DSCI":  "Data Science",
    "DSM":   "Decision Sciences and Management",
    "DSGN":  "Design",
    "DTHY":  "Dental Hygiene",
    "ECSE":  "Early Childhood and Special Education",
    "ECON":  "Economics",
    "EDHS":  "Education and Human Services",
    "EDUC":  "Education",
    "EDP":   "Educational Psychology",
    "EE":    "Electrical Engineering",
    "ENCP":  "Engineering Capstone",
    "ENGL":  "English",
    "ENGR":  "Engineering",
    "ENLM":  "Environmental and Natural Resources Law",
    "ENTO":  "Entomology",
    "ENTR":  "Entrepreneurship",
    "ENVE":  "Environmental Engineering",
    "ENVP":  "Environmental Protection",
    "ESL":   "English as a Second Language",
    "ESLP":  "English as a Second Language",
    "ESWS":  "Environmental Soil and Water Sciences",
    "ETEC":  "Educational Technology",
    "EXCG":  "Exercise and Sport Science",
    "EXPH":  "Exercise Physiology",
    "FCLT":  "Facilities Management",
    "FDM":   "Fashion Design and Merchandising",
    "FDNT":  "Food and Nutrition",
    "FDST":  "Food Science",
    "FILM":  "Film Studies",
    "FIN":   "Finance",
    "FIS":   "Forensic and Investigative Science",
    "FLIT":  "Foreign Literature",
    "FMAN":  "Forest Management",
    "FNRS":  "Forensic Science",
    "FOR":   "Forestry",
    "FRAN":  "French",
    "FRCH":  "French",
    "GEN":   "General Studies",
    "GEOG":  "Geography",
    "GEOL":  "Geology",
    "GER":   "German",
    "GERM":  "German",
    "GERO":  "Gerontology",
    "GIS":   "Geographic Information Science",
    "GSCM":  "Global Supply Chain Management",
    "HIIM":  "Health Information Management",
    "HIST":  "History",
    "HLSC":  "Health Sciences",
    "HN&F":  "Human Nutrition and Foods",
    "HONR":  "Honors",
    "HORT":  "Horticulture",
    "HOSP":  "Hospitality Management",
    "HRMG":  "Human Resource Management",
    "HSAD":  "Health Services Administration",
    "HTOR":  "History",
    "HUM":   "Humanities",
    "HWB":   "Health and Wellness",
    "ID":    "Interior Design",
    "IDT":   "Instructional Design and Technology",
    "IE":    "Industrial Engineering",
    "IENG":  "Industrial Engineering",
    "IEP":   "Intensive English Program",
    "IH&S":  "Industrial Hygiene and Safety",
    "IMC":   "Integrated Marketing Communications",
    "IMMB":  "Immunology and Microbiology",
    "INBS":  "International Business",
    "INDS":  "Interdisciplinary Studies",
    "INTS":  "International Studies",
    "ITAL":  "Italian",
    "JAPN":  "Japanese",
    "JRL":   "Journalism",
    "JOUR":  "Journalism",
    "LANG":  "Languages",
    "LARC":  "Landscape Architecture",
    "LAT":   "Latin",
    "LAW":   "Law",
    "LDR":   "Leadership Studies",
    "LING":  "Linguistics",
    "MAE":   "Mechanical and Aerospace Engineering",
    "MANG":  "Management",
    "MATH":  "Mathematics",
    "MBA":   "Business Administration",
    "ME":    "Mechanical Engineering",
    "MDIA":  "Media Studies",
    "MDS":   "Medical Diagnostic Sonography",
    "MICB":  "Microbiology",
    "MILS":  "Military Science",
    "MINE":  "Mining Engineering",
    "MIST":  "Management Information Systems",
    "MKTG":  "Marketing",
    "MRKT":  "Marketing",
    "MSEN":  "Materials Science and Engineering",
    "MSCI":  "Military Science",
    "MUSC":  "Music",
    "MUS":   "Music",
    "NAS":   "Native American Studies",
    "NBAN":  "Nursing and Business Administration",
    "NRES":  "Natural Resource Economics",
    "NREC":  "Natural Resource Economics",
    "NRSC":  "Neuroscience",
    "NSCI":  "Natural Sciences",
    "NSG":   "Nursing",
    "NURS":  "Nursing",
    "NUTR":  "Nutrition",
    "OENG":  "Other Engineering",
    "ORGL":  "Organizational Leadership",
    "ORIN":  "Orientation",
    "OTH":   "Other",
    "PALM":  "Physician Assistant and Legal Medicine",
    "PASS":  "Physician Assistant Studies",
    "PATH":  "Pathology",
    "PBHL":  "Public Health",
    "PCOL":  "Pharmacology",
    "PE":    "Physical Education",
    "PET":   "Petroleum Engineering",
    "PHAR":  "Pharmacy",
    "PHIL":  "Philosophy",
    "PHSC":  "Physical Science",
    "PHYS":  "Physics",
    "PLSC":  "Plant Science",
    "PNGE":  "Petroleum and Natural Gas Engineering",
    "POLS":  "Political Science",
    "PORT":  "Portuguese",
    "PPTH":  "Plant Pathology",
    "PR":    "Public Relations",
    "PSIO":  "Physiology",
    "PSL":   "Professional Studies",
    "PSYC":  "Psychology",
    "PUBH":  "Public Health",
    "RBA":   "Recreational Business Administration",
    "RDNG":  "Reading",
    "REAL":  "Real Estate",
    "RECR":  "Recreation",
    "REHB":  "Rehabilitation",
    "RELG":  "Religious Studies",
    "RESM":  "Research Methods",
    "ROBE":  "Robert C. Byrd Health Sciences",
    "RPTR":  "Respiratory Therapy",
    "RT":    "Respiratory Therapy",
    "RUSS":  "Russian",
    "SAFE":  "Safety Management",
    "SAFM":  "Safety Management",
    "SBEN":  "Small Business and Entrepreneurship",
    "SCFD":  "School Finance and District Management",
    "SEES":  "Science Education and Environmental Science",
    "SEP":   "Sport and Exercise Psychology",
    "SHED":  "School Health Education",
    "SLAV":  "Slavic Studies",
    "SM":    "Sport Management",
    "SOC":   "Sociology",
    "SOCA":  "Sociology and Anthropology",
    "SOCI":  "Sociology",
    "SOWK":  "Social Work",
    "SPAN":  "Spanish",
    "SPED":  "Special Education",
    "SPSC":  "Sport Sciences",
    "SRVL":  "Survival Skills",
    "STAT":  "Statistics",
    "STCM":  "Strategic Communication",
    "SUST":  "Sustainability",
    "THET":  "Theatre",
    "THEA":  "Theatre",
    "ULIB":  "University Library",
    "USAF":  "Air Force ROTC",
    "VETS":  "Veterinary Sciences",
    "WDSC":  "Wood Science",
    "WGST":  "Women's and Gender Studies",
    "WMAN":  "Wildlife Management",
    "WRIT":  "Writing",
    "WS":    "Women's Studies",
    "WVUE":  "WVU Extension",
}


def main(test_mode=False):
    res = supabase.table("schools").select("id").eq(
        "name", "West Virginia University"
    ).execute()
    if not res.data:
        print("ERROR: West Virginia University not found in schools table")
        return
    school_id = res.data[0]["id"]
    print(f"School ID: {school_id}")

    res = supabase.table("programs").select("id, name").eq(
        "school_id", school_id
    ).execute()

    import time
    time.sleep(0.15)

    programs = res.data
    print(f"Found {len(programs)} programs\n")

    updated = 0
    skipped = 0
    unknown = []

    for prog in programs:
        old_name = prog["name"]
        new_name = SUBJECT_NAMES.get(old_name)

        if not new_name:
            unknown.append(old_name)
            skipped += 1
            continue

        if old_name == new_name:
            skipped += 1
            continue

        print(f"  {old_name:10s} → {new_name}")
        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update(
                        {"name": new_name}
                    ).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"    ERROR: {e}")
                    else:
                        import time; time.sleep(2 ** attempt)
            import time; time.sleep(0.15)
        updated += 1

    print(f"\n{'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
    if unknown:
        print(f"\nStill unknown ({len(unknown)}):")
        for code in sorted(unknown):
            print(f"  {code}")


if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    main(test_mode)