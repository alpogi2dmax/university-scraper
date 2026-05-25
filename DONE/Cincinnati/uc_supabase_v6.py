import csv
import os
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

CSV_FILE    = "uc_courses_v6.csv"
SCHOOL_NAME = "University of Cincinnati"
SCHOOL_TYPE = "Public University"
CATALOG_URL = "https://www.uc.edu/campus-life/registrar/registration/courses.html"


# ----------------------------
# SUPABASE HELPERS
# ----------------------------
def upsert_school(name, school_type, catalog_url):
    res = supabase.table("schools").select("id").eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": name, "type": school_type, "catalog_url": catalog_url}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name, credential="", url=""):
    res = supabase.table("programs").select("id").eq("school_id", school_id).eq("name", name).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": credential, "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, code, name, description, prerequisites):
    res = supabase.table("courses").select("id").eq("program_id", program_id).eq("code", code).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("courses").insert(
        {"program_id": program_id, "code": code, "name": name,
         "description": description, "prerequisites": prerequisites}
    ).execute()
    return res.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    res = supabase.table("program_courses").select("id").eq("program_id", program_id).eq("course_id", course_id).execute()
    if res.data:
        return
    supabase.table("program_courses").insert(
        {"program_id": program_id, "course_id": course_id, "position": position}
    ).execute()


# ----------------------------
# MAIN
# ----------------------------
def main():
    # Read CSV
    rows = []
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    print(f"Loaded {len(rows):,} rows from {CSV_FILE}")

    # Upsert school
    school_id = upsert_school(SCHOOL_NAME, SCHOOL_TYPE, CATALOG_URL)
    print(f"School ID: {school_id}")

    # Group rows by program name
    programs: dict[str, list] = {}
    for row in rows:
        prog = row["Program Name"].strip()
        if prog not in programs:
            programs[prog] = []
        programs[prog].append(row)

    print(f"Found {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total_courses = 0
    total_errors  = 0

    for prog_name, prog_rows in programs.items():
        print(f"  [{prog_name}] {len(prog_rows)} courses", end=" ... ", flush=True)

        # Upsert program
        if prog_name not in program_cache:
            program_cache[prog_name] = upsert_program(
                school_id,
                prog_name,
                credential=prog_rows[0].get("Credential", ""),
                url="",
            )
        program_id = program_cache[prog_name]

        inserted = 0
        for position, row in enumerate(prog_rows):
            code        = row["Course Code"].strip()
            name        = row["Course Name"].strip()
            description = row["Description"].strip()
            prereqs     = row["Prerequisites"].strip()

            if not code or not name:
                continue

            try:
                course_id = upsert_course(program_id, code, name, description, prereqs)
                upsert_program_course(program_id, course_id, position)
                inserted += 1
            except Exception as e:
                print(f"\n    ERROR {code}: {e}")
                total_errors += 1

        total_courses += inserted
        print(f"{inserted} upserted")

    print(f"\nDone. {total_courses:,} courses upserted, {total_errors} errors.")


if __name__ == "__main__":
    main()