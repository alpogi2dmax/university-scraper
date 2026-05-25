"""
Manhattan Area Technical College — Supabase Uploader
Reads manhattantech_courses.csv and upserts into schools / programs / courses.

Run:
    python3 manhattantech_supabase.py
"""

import csv
import os
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "manhattantech_courses.csv"
SCHOOL_NAME = "Manhattan Area Technical College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://manhattantech.edu/course-search"


def upsert_school():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": SCHOOL_NAME, "type": SCHOOL_TYPE, "catalog_url": CATALOG_URL}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name):
    if not name:
        name = "General"
    res = (
        supabase.table("programs")
        .select("id")
        .eq("school_id", school_id)
        .eq("name", name)
        .execute()
    )
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": "", "url": CATALOG_URL}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, row):
    code = row["Course Code"].strip()
    if not code:
        return
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", code)
        .execute()
    )
    if res.data:
        supabase.table("courses").update({
            "name":          row["Course Name"].strip(),
            "description":   row["Description"].strip(),
            "prerequisites": row["Prerequisites"].strip(),
        }).eq("id", res.data[0]["id"]).execute()
    else:
        supabase.table("courses").insert({
            "program_id":    program_id,
            "code":          code,
            "name":          row["Course Name"].strip(),
            "description":   row["Description"].strip(),
            "prerequisites": row["Prerequisites"].strip(),
            "url":           CATALOG_URL,
        }).execute()


def main():
    print(f"Reading {CSV_FILE}...")
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"  {len(rows):,} rows loaded")

    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}")

    # Group by program
    programs: dict[str, list] = {}
    for row in rows:
        programs.setdefault(row["Program Name"], []).append(row)
    print(f"  {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total_upserted = 0

    for i, (prog_name, courses) in enumerate(programs.items(), 1):
        print(f"[{i:3d}/{len(programs)}] {prog_name or 'General'} ({len(courses)} courses)...", end=" ", flush=True)
        try:
            if prog_name not in program_cache:
                program_cache[prog_name] = upsert_program(school_id, prog_name)
            program_id = program_cache[prog_name]

            for row in courses:
                upsert_course(program_id, row)
                total_upserted += 1

            print(f"{len(courses)} upserted")
            time.sleep(0.2)

        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total_upserted:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    main()