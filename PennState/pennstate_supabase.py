"""
Penn State University — Supabase Uploader
Reads pennstate_courses.csv and upserts into Supabase.

Usage:
    pip install supabase
    python3 pennstate_supabase.py
"""

import csv
import os
import re
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
CSV_FILE     = "pennstate_courses.csv"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ── Supabase helpers ──────────────────────────────────────────────────────────

def upsert_school(name, school_type, catalog_url):
    existing = supabase.table("schools").select("id").eq("name", name).execute()
    if existing.data:
        return existing.data[0]["id"]
    result = supabase.table("schools").insert({
        "name": name, "type": school_type, "catalog_url": catalog_url
    }).execute()
    return result.data[0]["id"]


def upsert_program(school_id, name, url=""):
    existing = supabase.table("programs").select("id").eq("school_id", school_id).eq("name", name).execute()
    if existing.data:
        pid = existing.data[0]["id"]
        if url:
            supabase.table("programs").update({"url": url}).eq("id", pid).execute()
        return pid
    result = supabase.table("programs").insert({
        "school_id": school_id, "name": name, "credential": "", "url": url
    }).execute()
    return result.data[0]["id"]


def upsert_course(program_id, code, name, description, prerequisites):
    existing = supabase.table("courses").select("id").eq("course_code", code).execute()
    if existing.data:
        return existing.data[0]["id"]
    result = supabase.table("courses").insert({
        "course_code":   code,
        "course_name":   name,
        "description":   description,
        "prerequisites": prerequisites,
    }).execute()
    return result.data[0]["id"]


def upsert_program_course(program_id, course_id, position):
    existing = (supabase.table("program_courses")
                .select("id")
                .eq("program_id", program_id)
                .eq("course_id", course_id)
                .execute())
    if not existing.data:
        supabase.table("program_courses").insert({
            "program_id": program_id,
            "course_id":  course_id,
            "position":   position,
        }).execute()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Upserting school...")
    school_id = upsert_school(
        "Pennsylvania State University",
        "Public University",
        "https://bulletins.psu.edu/university-course-descriptions/undergraduate/",
    )
    print(f"  school_id = {school_id}")

    program_cache = {}  # program_name → program_id
    position_counter = {}  # program_id → position

    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows   = list(reader)

    total = len(rows)
    print(f"Processing {total} courses...\n")

    for i, row in enumerate(rows):
        dept_name    = row["Program Name"].strip()
        course_code  = row["Course Code"].strip()
        course_name  = row["Course Name"].strip()
        description  = row["Description"].strip()
        prerequisites = row["Prerequisites"].strip()

        if not course_code:
            continue

        # Program
        if dept_name not in program_cache:
            pid = upsert_program(school_id, dept_name)
            program_cache[dept_name] = pid
            position_counter[pid]    = 0
            print(f"  [{i+1}/{total}] New program: {dept_name} (id={pid})")
        pid = program_cache[dept_name]

        # Course
        cid = upsert_course(pid, course_code, course_name, description, prerequisites)

        # Link
        position_counter[pid] += 1
        upsert_program_course(pid, cid, position_counter[pid])

        if (i + 1) % 500 == 0:
            print(f"  [{i+1}/{total}] courses processed...")

    print(f"\nDone! {total} courses uploaded.")


if __name__ == "__main__":
    main()