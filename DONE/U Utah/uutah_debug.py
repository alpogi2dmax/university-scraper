from dotenv import load_dotenv
from supabase import create_client
import os

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# Find Utah's school record
school = supabase.table("schools").select("id, name").eq("name", "University of Utah").execute()
print("School:", school.data)

if school.data:
    school_id = school.data[0]["id"]
    # Get Utah's programs
    progs = supabase.table("programs").select("id, name").eq("school_id", school_id).limit(5).execute()
    print("Programs:", progs.data)

    if progs.data:
        prog_id = progs.data[0]["id"]
        # Get courses for first program
        courses = supabase.table("courses").select("code, prerequisites").eq("program_id", prog_id).limit(5).execute()
        print(f"\nCourses in '{progs.data[0]['name']}':")
        for c in courses.data:
            print(f"  {c['code']} | {repr(c['prerequisites'])}")