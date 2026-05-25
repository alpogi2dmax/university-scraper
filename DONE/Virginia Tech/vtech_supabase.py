"""
Virginia Tech — Supabase Uploader
Reads vtech_courses.csv and upserts into schools / programs / courses.

Setup:
    pip install supabase python-dotenv

.env:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_KEY=your-service-role-key

Run:
    python3 vtech_supabase.py
"""

import csv
import os
import time
import sys
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "vtech_courses.csv"
SCHOOL_NAME = "Virginia Tech"
SCHOOL_TYPE = "Public University"
CATALOG_URL = "https://catalog.vt.edu/undergraduate/course-descriptions/"


# ── Supabase helpers (select-first pattern) ───────────────────────────────────

def upsert_school():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("schools").insert(
        {"name": SCHOOL_NAME, "type": SCHOOL_TYPE, "catalog_url": CATALOG_URL}
    ).execute()
    return res.data[0]["id"]


def upsert_program(school_id, name, url):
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
        {"school_id": school_id, "name": name, "credential": "", "url": url}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, row):
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", row["Course Code"])
        .execute()
    )
    if res.data:
        return
    supabase.table("courses").insert({
        "program_id":    program_id,
        "code":          row["Course Code"],
        "name":          row["Course Name"],
        "description":   row["Description"],
        "prerequisites": row["Prerequisites"],
        "url":           f"{CATALOG_URL}{row['Course Code'].split()[0].lower()}/",
    }).execute()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print(f"Reading {CSV_FILE}...")
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"  {len(rows)} rows loaded")

    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}")

    # Group by program
    programs: dict[str, list] = {}
    for row in rows:
        programs.setdefault(row["Program Name"], []).append(row)
    print(f"  {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total_courses = 0

    for i, (prog_name, courses) in enumerate(programs.items(), 1):
        print(f"[{i:3d}/{len(programs)}] {prog_name} ({len(courses)} courses)...", end=" ", flush=True)
        try:
            if prog_name not in program_cache:
                slug = courses[0]["Course Code"].split()[0].lower()
                url  = f"{CATALOG_URL}{slug}/"
                program_cache[prog_name] = upsert_program(school_id, prog_name, url)
            program_id = program_cache[prog_name]

            for row in courses:
                upsert_course(program_id, row)
                total_courses += 1

            print(f"{len(courses)} upserted")
            time.sleep(0.2)

        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total_courses:,} total courses upserted to Supabase.")


if __name__ == "__main__":
    main()