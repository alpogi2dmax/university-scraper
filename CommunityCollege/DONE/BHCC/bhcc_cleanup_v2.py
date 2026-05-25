"""
Program Name Cleanup — Round 2 (unmapped codes)
Fills in the remaining unmapped subject codes for BHCC, DCC, and KCC.
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

BHCC_MAP = {
    "ELL": "English Language Learning",
    "ETE": "Electrical Technology",
    "General": "General",
}

DCC_MAP = {
    "CADD": "Computer-Aided Drafting & Design",
    "CCSS": "Career & College Success Skills",
    "CHTC": "Chemical Technology",
    "CITS": "Computer Information Technology",
    "CIVT": "Civil Technology",
    "CMST": "Communication Studies",
    "CULA": "Culinary Arts",
    "DMSU": "Diagnostic Medical Sonography",
    "DMTP": "Diagnostic Medical Technology",
    "ELET": "Electronics Technology",
    "ELLT": "English Language Learning Technology",
    "ELST": "Electrical Studies",
    "EMTE": "Emergency Medical Technology",
    "ENRE": "Environmental Studies",
    "ESLN": "English as a Second Language",
    "ESTH": "Esthetics",
    "FNAR": "Fine Arts",
    "FPTC": "Fire Protection Technology",
    "FSED": "Fire Science & Emergency",
    "HACR": "Heating, Air Conditioning & Refrigeration",
    "HEIT": "Health Information Technology",
    "HESC": "Health Sciences",
    "HOST": "Hospitality & Tourism",
    "HSEM": "Homeland Security & Emergency Management",
    "HUMA": "Humanities",
    "ICVT": "Invasive Cardiovascular Technology",
    "INCO": "Interior Construction",
    "MANF": "Manufacturing",
    "MANG": "Management",
    "MARK": "Marketing",
    "MILS": "Military Science",
    "MLTS": "Medical Laboratory Technology",
    "MOVH": "Motor Vehicle Mechanics",
    "MSTH": "Massage Therapy",
    "MTTC": "Machine Tool Technology",
    "MUSB": "Music Business",
    "NUMT": "Nuclear Medicine Technology",
    "OCTA": "Occupational Therapy Assistant",
    "OPHT": "Ophthalmic Technology",
    "PAST": "Paralegal Studies",
    "PHYE": "Physical Education",
    "POLI": "Political Science",
    "PRNU": "Practical Nursing",
    "PSOM": "Paramedicine",
    "PTAP": "Physical Therapist Assistant",
    "RATH": "Radiologic Technology",
    "RLST": "Religious Studies",
    "RSPT": "Respiratory Therapy",
    "SCIE": "Science",
    "SCSP": "Speech",
    "STTB": "Sterile Processing",
    "TEAC": "Teacher Education",
    "TECH": "Technology",
    "THEA": "Theatre",
    "VETA": "Veterinary Assistant",
    "VETT": "Veterinary Technology",
    "VISC": "Visual Communication",
    "WELL": "Wellness",
    "WLDG": "Welding",
    "WWTC": "Water & Wastewater Technology",
}

KCC_MAP = {
    "EEGT": "Electroencephalography Technology",
    "EMT":  "Emergency Medical Technology",
    "ENGR": "Engineering",
    "ENTE": "Environmental Technology",
    "FYS":  "First Year Seminar",
    "GRDE": "General Education",
    "HNRS": "Honors",
    "INTL": "International Studies",
    "ISS":  "Interdisciplinary Social Science",
    "IT":   "Information Technology",
    "LITE": "Literacy Education",
    "MEAS": "Medical Administrative Services",
    "MRI":  "Magnetic Resonance Imaging",
    "MUSI": "Music",
    "OIT":  "Occupational & Industrial Technology",
    "PE":   "Physical Education",
    "PEHL": "Physical Education & Health",
    "PEP":  "Physical Education Performance",
    "POSC": "Political Science",
    "PTA":  "Physical Therapist Assistant",
    "RADI": "Radiologic Technology",
    "SCIE": "Science",
    "SERV": "Service Learning",
    "THEA": "Theatre",
}

SCHOOLS = [
    {
        "id":   "ca121276-d56f-4229-85d1-87a3bc92767e",
        "name": "Bunker Hill Community College",
        "map":  BHCC_MAP,
    },
    {
        "id":   "15456efc-8613-4319-a65b-64a3c7eee580",
        "name": "Delgado Community College",
        "map":  DCC_MAP,
    },
    {
        "id":   "b7203559-4cc2-4655-8754-c2f121d386ed",
        "name": "Kellogg Community College",
        "map":  KCC_MAP,
    },
]


def update_school(school, test_mode):
    school_id   = school["id"]
    school_name = school["name"]
    code_map    = school["map"]

    res      = supabase.table("programs").select("id, name").eq("school_id", school_id).execute()
    programs = res.data
    print(f"\n{'='*60}")
    print(f"{school_name} — {len(programs)} programs")
    print(f"{'='*60}")

    updated, skipped, unknown = 0, 0, []
    for prog in programs:
        old_name = prog["name"]
        new_name = code_map.get(old_name)
        if new_name is None:
            skipped += 1; continue
        if new_name == old_name:
            skipped += 1; continue
        print(f"  {'[TEST] ' if test_mode else ''}UPDATE  {old_name:12s} → {new_name}")
        if not test_mode:
            for attempt in range(3):
                try:
                    supabase.table("programs").update({"name": new_name}).eq("id", prog["id"]).execute()
                    break
                except Exception as e:
                    if attempt == 2: print(f"    ERROR: {e}")
                    else: time.sleep(2 ** attempt)
            time.sleep(0.1)
        updated += 1

    print(f"\n  {'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")


def main(test_mode=False):
    for school in SCHOOLS:
        update_school(school, test_mode)

if __name__ == "__main__":
    main(test_mode="--test" in sys.argv)