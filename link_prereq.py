# run_link_prereqs.py
import os
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

def link_prerequisites():
    print("Linking prerequisites...")

    all_db_courses = supabase.table("courses").select("id, code, prerequisites").execute().data
    code_to_id = {row["code"]: row["id"] for row in all_db_courses}

    print(f"  Total courses: {len(all_db_courses)}")
    print(f"  Courses with prerequisites: {len([r for r in all_db_courses if r.get('prerequisites')])}")

    linked = 0
    skipped = 0
    for course in all_db_courses:
        if not course.get("prerequisites"):
            continue

        course_id = course["id"]
        prereq_codes = [c.strip() for c in course["prerequisites"].split(",")]

        for prereq_code in prereq_codes:
            prereq_id = code_to_id.get(prereq_code)
            if prereq_id and prereq_id != course_id:
                try:
                    res = supabase.table("course_prerequisites").select("id") \
                        .eq("course_id", course_id) \
                        .eq("prerequisite_course_id", prereq_id).execute()
                    if not res.data:
                        supabase.table("course_prerequisites").insert(
                            {"course_id": course_id, "prerequisite_course_id": prereq_id}
                        ).execute()
                        linked += 1
                        time.sleep(0.05)
                except Exception as e:
                    print(f"  Warning: {course['code']} -> {prereq_code}: {e}")
                    time.sleep(1)
            else:
                skipped += 1

    print(f"  → {linked} links created")
    print(f"  → {skipped} codes not matched")

if __name__ == "__main__":
    link_prerequisites()