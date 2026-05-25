"""
Credential Cleanup — BHCC, DCC, KCC, Manchester CC
Assigns credentials (AA, AS, AAS, Certificate) to programs.

Run:
    python3 cleanup_credentials_v4.py --test
    python3 cleanup_credentials_v4.py
"""

import os, sys, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOL_IDS = {
    "Bunker Hill Community College": "ca121276-d56f-4229-85d1-87a3bc92767e",
    "Delgado Community College":     "15456efc-8613-4319-a65b-64a3c7eee580",
    "Kellogg Community College":     "b7203559-4cc2-4655-8754-c2f121d386ed",
    "Manchester Community College":  "dd70dd53-bb8d-4147-af69-a37f4e8cd4ea",
}

AA   = "AA"
AS   = "AS"
AAS  = "AAS"
CERT = "Certificate"

BHCC_CREDS = {
    "Accounting":                   AAS,
    "Allied Health":                AAS,
    "Arabic":                       AA,
    "Astronomy":                    AS,
    "Biology":                      AS,
    "Biomedical Engineering":       AS,
    "Business":                     AAS,
    "Chemistry":                    AS,
    "Chinese":                      AA,
    "Communication":                AA,
    "Computed Tomography":          CERT,
    "Computer Media Technology":    AAS,
    "Computer Science":             AS,
    "Computers":                    AAS,
    "Criminal Justice":             AAS,
    "Culinary Arts":                AAS,
    "Early Childhood Education":    AAS,
    "Economics":                    AA,
    "Education":                    AA,
    "Electric Power Utility":       AAS,
    "Electrical Technology":        AAS,
    "Emergency Medical Responder":  CERT,
    "Emergency Medical Services":   AAS,
    "Emergency Medical Technician": CERT,
    "Emergency Services Management": AAS,
    "English":                      AA,
    "English as a Second Language": CERT,
    "English Language Learning":    CERT,
    "Environmental":                AS,
    "Environmental Science":        AS,
    "Film":                         AA,
    "Finance":                      AAS,
    "Fire Protection Systems":      AAS,
    "French":                       AA,
    "General":                      "",
    "Geographic Information Systems": AAS,
    "Geography":                    AA,
    "German":                       AA,
    "History":                      AA,
    "Honors":                       "",
    "Horticulture":                 AAS,
    "Human Services":               AAS,
    "Humanities":                   AA,
    "Interior Design":              AAS,
    "Italian":                      AA,
    "Japanese":                     AA,
    "Korean":                       AA,
    "Literature":                   AA,
    "Machine Tool Technology":      AAS,
    "Management":                   AAS,
    "Marine Science":               AS,
    "Mathematics":                  AS,
    "Medical Laboratory":           AAS,
    "Medical Laboratory Technology": AAS,
    "Migration Studies":            AA,
    "Music":                        AA,
    "Natural Health Professions":   AAS,
    "Nursing":                      AAS,
    "Office Information Management": AAS,
    "Paralegal":                    AAS,
    "Philosophy":                   AA,
    "Phlebotomy":                   CERT,
    "Physics":                      AS,
    "Political Science":            AA,
    "Portuguese":                   AA,
    "Psychology":                   AA,
    "Reading":                      "",
    "Religion":                     AA,
    "Russian":                      AA,
    "Science":                      AS,
    "Social Work":                  AA,
    "Sociology":                    AA,
    "Sonography":                   AAS,
    "Spanish":                      AA,
    "Sports Management":            AAS,
    "Surgical Technology":          AAS,
    "Theatre":                      AA,
    "Visual & Media Arts":          AA,
}

DCC_CREDS = {
    "Academic Literacy":                        "",
    "Accounting":                               AAS,
    "Administrative Office Technology":         AAS,
    "Aerospace Studies (AFROTC)":               "",
    "American Sign Language Studies":           CERT,
    "Anthropology":                             AA,
    "Architecture":                             AAS,
    "Barbering":                                CERT,
    "Biology":                                  AS,
    "Biotechnology":                            AAS,
    "Business General":                         AAS,
    "Business Law":                             CERT,
    "Career & College Success Skills":          "",
    "Carpentry":                                AAS,
    "Chemical Technology":                      AAS,
    "Chemistry":                                AS,
    "Child Development & Youth Care":           AAS,
    "Civil Technology":                         AAS,
    "Communication Studies":                    AA,
    "Computer Information Science":             AS,
    "Computer Information Technology":          AAS,
    "Computer Networking":                      AAS,
    "Computer-Aided Drafting & Design":         AAS,
    "Cosmetology":                              CERT,
    "Criminal Justice":                         AAS,
    "Culinary Arts":                            AAS,
    "Diagnostic Medical Sonography":            AAS,
    "Diagnostic Medical Technology":            AAS,
    "Economics":                                AA,
    "Electrical Studies":                       AAS,
    "Electrical Technology":                    AAS,
    "Electronics Technology":                   AAS,
    "Emergency Medical Technology":             AAS,
    "English":                                  AA,
    "English as a Second Language":             CERT,
    "English Language Learning Technology":     CERT,
    "Environmental Studies":                    AS,
    "Esthetics":                                CERT,
    "Fine Arts":                                AA,
    "Fire Protection Technology":               AAS,
    "Fire Science & Emergency":                 AAS,
    "French":                                   AA,
    "Geology":                                  AS,
    "Health Information Technology":            AAS,
    "Health Sciences":                          AAS,
    "Heating, Air Conditioning & Refrigeration": AAS,
    "History":                                  AA,
    "Homeland Security & Emergency Management": AAS,
    "Hospitality & Tourism":                    AAS,
    "Humanities":                               AA,
    "Interior Construction":                    AAS,
    "Invasive Cardiovascular Technology":       AAS,
    "Machine Tool Technology":                  AAS,
    "Management":                               AAS,
    "Manufacturing":                            AAS,
    "Marketing":                                AAS,
    "Massage Therapy":                          CERT,
    "Mathematics":                              AS,
    "Medical Laboratory Technology":            AAS,
    "Military Science":                         "",
    "Motor Vehicle Mechanics":                  AAS,
    "Music":                                    AA,
    "Music Business":                           AAS,
    "Nuclear Medicine Technology":              AAS,
    "Nursing":                                  AAS,
    "Occupational Therapy Assistant":           AAS,
    "Ophthalmic Technology":                    AAS,
    "Paralegal Studies":                        AAS,
    "Paramedicine":                             AAS,
    "Pharmacy Technology":                      AAS,
    "Philosophy":                               AA,
    "Physical Education":                       AA,
    "Physical Therapist Assistant":             AAS,
    "Physics":                                  AS,
    "Political Science":                        AA,
    "Practical Nursing":                        CERT,
    "Psychology":                               AA,
    "Radiologic Technology":                    AAS,
    "Religious Studies":                        AA,
    "Respiratory Therapy":                      AAS,
    "Science":                                  AS,
    "Sociology":                                AA,
    "Spanish":                                  AA,
    "Speech":                                   AA,
    "Sterile Processing":                       CERT,
    "Surgical Technology":                      AAS,
    "Teacher Education":                        AA,
    "Technology":                               AAS,
    "Theatre":                                  AA,
    "Veterinary Assistant":                     CERT,
    "Veterinary Technology":                    AAS,
    "Visual Communication":                     AAS,
    "Water & Wastewater Technology":            AAS,
    "Welding":                                  AAS,
    "Wellness":                                 "",
}

KCC_CREDS = {
    "Accounting":                       AAS,
    "Agriculture":                      AAS,
    "Allied Health":                    AAS,
    "Animation":                        AAS,
    "Anthropology":                     AA,
    "Art":                              AA,
    "Astronomy":                        AS,
    "Aviation":                         AAS,
    "Biology":                          AS,
    "Business Administration":          AAS,
    "Business Entrepreneurship":        AAS,
    "Chemistry":                        AS,
    "Communication":                    AA,
    "Computed Tomography":              CERT,
    "Computer & Electronics Technology": AAS,
    "Computer Programming":             AAS,
    "Criminal Justice":                 AAS,
    "Database Administration":          AAS,
    "Dental Hygiene":                   AAS,
    "Drafting":                         AAS,
    "Early Childhood Education":        AAS,
    "Economics":                        AA,
    "Education":                        AA,
    "Electroencephalography Technology": AAS,
    "Emergency Medical Technology":     AAS,
    "Engineering":                      AS,
    "English":                          AA,
    "Environmental Technology":         AAS,
    "First Year Seminar":               "",
    "French":                           AA,
    "General":                          "",
    "General Education":                "",
    "Geography":                        AA,
    "History":                          AA,
    "Honors":                           "",
    "Human Services":                   AAS,
    "Humanities":                       AA,
    "Information Technology":           AAS,
    "Interdisciplinary Social Science":  AA,
    "International Studies":            AA,
    "Journalism":                       AA,
    "Literacy Education":               "",
    "Magnetic Resonance Imaging":       CERT,
    "Mathematics":                      AS,
    "Medical Administrative Services":  AAS,
    "Music":                            AA,
    "Nursing":                          AAS,
    "Occupational & Industrial Technology": AAS,
    "Philosophy":                       AA,
    "Physical Education":               AA,
    "Physical Education & Health":      AA,
    "Physical Education Performance":   AA,
    "Physical Therapist Assistant":     AAS,
    "Physics":                          AS,
    "Political Science":                AA,
    "Psychology":                       AA,
    "Radiologic Technology":            AAS,
    "Science":                          AS,
    "Service Learning":                 "",
    "Sociology":                        AA,
    "Spanish":                          AA,
    "Theatre":                          AA,
}

MCCNH_CREDS = {
    "Accounting":                           AAS,
    "Advanced Manufacturing Technology":    AAS,
    "Allied Health":                        AAS,
    "American Sign Language":               CERT,
    "Anthropology":                         AA,
    "Automotive Technology":                AAS,
    "Biology":                              AS,
    "Building Construction":                AAS,
    "Business":                             AAS,
    "Chemistry":                            AS,
    "Computer Aided Design":                AAS,
    "Computer Information Systems XR":      AAS,
    "Computer Science and Innovation":      AS,
    "Computer Science Artificial Intelligence": AS,
    "Cybersecurity":                        AAS,
    "Early Childhood Education":            AAS,
    "Earth Science/Environmental Science":  AS,
    "Economics":                            AA,
    "Electrical Technology":                AAS,
    "English":                              AA,
    "Facilities Management":                AAS,
    "Finance":                              AAS,
    "Fine Arts":                            AA,
    "First Year Essentials":                "",
    "French":                               AA,
    "General Studies":                      AA,
    "Geography":                            AA,
    "Geology":                              AS,
    "Graphic Design":                       AAS,
    "Health and Exercise Science":          AAS,
    "Health and Exercise Science Allied Health": AAS,
    "Heating, Ventilation & Air Conditioning": AAS,
    "History":                              AA,
    "Human Services":                       AAS,
    "Humanities":                           AA,
    "Interior Design":                      AAS,
    "Keyboarding":                          CERT,
    "Liberal Arts":                         AA,
    "Life Science":                         AS,
    "Marketing":                            AAS,
    "Mathematics":                          AS,
    "Nursing":                              AAS,
    "Philosophy":                           AA,
    "Physics":                              AS,
    "Political Science":                    AA,
    "Power Sports":                         AAS,
    "Psychology":                           AA,
    "Robotics":                             AAS,
    "Sociology":                            AA,
    "Spanish":                              AA,
    "Teacher Education":                    AA,
    "Welding":                              AAS,
}

SCHOOL_MAPS = {
    "Bunker Hill Community College": BHCC_CREDS,
    "Delgado Community College":     DCC_CREDS,
    "Kellogg Community College":     KCC_CREDS,
    "Manchester Community College":  MCCNH_CREDS,
}


def main():
    test_mode = "--test" in sys.argv

    for school_name, cred_map in SCHOOL_MAPS.items():
        school_id = SCHOOL_IDS[school_name]
        res       = supabase.table("programs").select("id,name,credential").eq("school_id", school_id).execute()
        programs  = res.data
        print(f"\n{school_name} — {len(programs)} programs")

        updated, skipped, unknown = 0, 0, []
        for prog in programs:
            name    = prog["name"]
            current = prog.get("credential") or ""
            cred    = cred_map.get(name)
            if cred is None:
                unknown.append(name); skipped += 1; continue
            if cred == current:
                skipped += 1; continue
            print(f"  {'[TEST] ' if test_mode else ''}SET  {name:45s} → {cred or '(blank)'}")
            if not test_mode:
                try:
                    supabase.table("programs").update({"credential": cred}).eq("id", prog["id"]).execute()
                    time.sleep(0.1)
                except Exception as e:
                    print(f"    ERROR: {e}")
            updated += 1

        print(f"  {'[TEST] ' if test_mode else ''}Updated: {updated}, Skipped: {skipped}")
        if unknown:
            print(f"  Unmapped ({len(unknown)}):")
            for n in sorted(unknown):
                print(f'    "{n}": "",')


if __name__ == "__main__":
    main()