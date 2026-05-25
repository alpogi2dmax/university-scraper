"""
Penn State University — Supabase Uploader
Reads pennstate_courses.csv and upserts into Supabase.

Usage:
    pip install supabase python-dotenv
    python3 pennstate_supabase.py
"""

import csv
import os
import re
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]
CSV_FILE     = "pennstate_courses.csv"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ── Supabase helpers ──────────────────────────────────────────────────────────

def retry(fn, retries=5):
    """Call fn(), retrying on connection errors with backoff."""
    for attempt in range(retries):
        try:
            return fn()
        except Exception as e:
            if attempt == retries - 1:
                raise
            wait = 2 ** attempt
            print(f"    ⚠ Error: {e} — retrying in {wait}s...")
            time.sleep(wait)


def upsert_school(name, school_type, catalog_url):
    existing = retry(lambda: supabase.table("schools").select("id").eq("name", name).execute())
    if existing.data:
        return existing.data[0]["id"]
    result = retry(lambda: supabase.table("schools").insert({
        "name": name, "type": school_type, "catalog_url": catalog_url
    }).execute())
    return result.data[0]["id"]


def upsert_program(school_id, name, url=""):
    existing = retry(lambda: supabase.table("programs").select("id")
                .eq("school_id", school_id).eq("name", name).execute())
    if existing.data:
        return existing.data[0]["id"]
    result = retry(lambda: supabase.table("programs").insert({
        "school_id": school_id, "name": name, "credential": "", "url": url
    }).execute())
    return result.data[0]["id"]


def upsert_course(program_id, code, name, description, prerequisites, url=""):
    existing = retry(lambda: supabase.table("courses").select("id")
                .eq("program_id", program_id).eq("code", code).execute())
    if existing.data:
        return existing.data[0]["id"]
    result = retry(lambda: supabase.table("courses").insert({
        "program_id":    program_id,
        "code":          code,
        "name":          name,
        "description":   description,
        "prerequisites": prerequisites,
        "url":           url or None,
    }).execute())
    return result.data[0]["id"]


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Upserting school...")
    school_id = upsert_school(
        "Pennsylvania State University",
        "Public University",
        "https://bulletins.psu.edu/university-course-descriptions/undergraduate/",
    )
    print(f"  school_id = {school_id}")

    program_cache = {}  # dept_name → program_id

    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = len(rows)
    print(f"Processing {total} courses...\n")

    # Set RESUME_FROM to skip already-uploaded rows (0 = start fresh)
    RESUME_FROM = 0

    for i, row in enumerate(rows):
        if i < RESUME_FROM:
            continue

        dept_name    = row["Program Name"].strip()
        course_code  = row["Course Code"].strip()
        course_name  = row["Course Name"].strip()
        description  = row["Description"].strip()
        prerequisites = row["Prerequisites"].strip()

        if not course_code:
            continue

        slug     = course_code.split()[0].lower()
        prog_url = f"https://bulletins.psu.edu/university-course-descriptions/undergraduate/{slug}/"

        if dept_name not in program_cache:
            pid = upsert_program(school_id, dept_name, prog_url)
            program_cache[dept_name] = pid
            print(f"  [{i+1}/{total}] New program: {dept_name} (id={pid})")
        pid = program_cache[dept_name]

        upsert_course(pid, course_code, course_name, description, prerequisites)

        if (i + 1) % 500 == 0:
            print(f"  [{i+1}/{total}] courses processed...")
            time.sleep(1)  # brief pause every 500 to avoid connection drops

    print(f"\nDone! {total} courses uploaded.")


if __name__ == "__main__":
    main()