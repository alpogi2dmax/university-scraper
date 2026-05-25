# run_link_prereqs.py
import os
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])


def link_prerequisites():
    print("Fetching schools...")
    schools = supabase.table("schools").select("id, name").execute().data
    print(f"  {len(schools)} schools found\n")

    total_linked  = 0
    total_skipped = 0

    for school in schools:
        school_id   = school["id"]
        school_name = school["name"]

        # Get all programs for this school
        programs = supabase.table("programs").select("id").eq("school_id", school_id).execute().data
        if not programs:
            continue
        program_ids = [p["id"] for p in programs]

        # Get all courses for this school (via program_id)
        # Supabase IN filter — batch if needed
        school_courses = []
        batch_size = 50
        for i in range(0, len(program_ids), batch_size):
            batch = program_ids[i:i + batch_size]
            res = supabase.table("courses").select("id, code, prerequisites") \
                .in_("program_id", batch).limit(10000).execute()
            school_courses.extend(res.data)

        if not school_courses:
            continue

        # Build code → id map scoped to this school
        code_to_id = {}
        for row in school_courses:
            code = row["code"]
            if code and code not in code_to_id:
                code_to_id[code] = row["id"]

        with_prereqs = [c for c in school_courses if c.get("prerequisites")]
        print(f"[{school_name}]")
        print(f"  {len(school_courses)} courses, {len(with_prereqs)} have prerequisites")

        linked  = 0
        skipped = 0

        for course in with_prereqs:
            course_id    = course["id"]
            prereq_codes = [c.strip() for c in course["prerequisites"].split(",") if c.strip()]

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
                    except Exception as e:
                        print(f"    Warning: {course['code']} -> {prereq_code}: {e}")
                        time.sleep(1)
                else:
                    skipped += 1

        print(f"  → {linked} links created, {skipped} codes not matched\n")
        total_linked  += linked
        total_skipped += skipped

    print(f"Done. {total_linked} total links created, {total_skipped} total unmatched.")


if __name__ == "__main__":
    link_prerequisites()