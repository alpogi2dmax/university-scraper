import os, re
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

def clean(text):
    return re.sub(r"\s+", " ", text).strip()

print("Fetching all courses from DB...")
all_db_courses = supabase.table("courses").select("id, code, description").execute().data
code_to_id = {row["code"]: row["id"] for row in all_db_courses}

print(f"Linking prerequisites for {len(all_db_courses)} courses...")
linked = 0

for course in all_db_courses:
    desc = course.get("description", "") or ""
    if "Prerequisite" not in desc:
        continue

    prereq_text = desc.split("Prerequisite", 1)[1]
    prereq_codes = re.findall(r"[A-Z]{2,4}\s*\d{1,3}[A-Z]?", prereq_text)

    for prereq_code in prereq_codes:
        prereq_code = clean(prereq_code)
        prereq_id = code_to_id.get(prereq_code)
        if prereq_id and prereq_id != course["id"]:
            res = supabase.table("course_prerequisites").select("id") \
                .eq("course_id", course["id"]) \
                .eq("prerequisite_course_id", prereq_id).execute()
            if not res.data:
                supabase.table("course_prerequisites").insert(
                    {"course_id": course["id"], "prerequisite_course_id": prereq_id}
                ).execute()
                linked += 1

print(f"Done. {linked} prerequisite links created.")