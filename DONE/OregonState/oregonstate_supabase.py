"""
Oregon State University — CSV → Supabase Uploader
Robust version with:
- dotenv loading
- retry logic
- connection reset handling
- throttling
- TAMU-compatible schema

Usage:
    pip install supabase python-dotenv httpx
    python3 oregonstate_supabase.py
"""

import csv
import os
import time
import httpx

from dotenv import load_dotenv
from supabase import create_client

# ──────────────────────────────────────────────────────────────────────────────
# ENV
# ──────────────────────────────────────────────────────────────────────────────

load_dotenv()

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

CSV_FILE = "oregonstate_courses.csv"

# ──────────────────────────────────────────────────────────────────────────────
# SUPABASE
# ──────────────────────────────────────────────────────────────────────────────

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Prevent long-lived HTTP/2 connection crashes
supabase.postgrest.session.headers.update({
    "Connection": "close"
})

# ──────────────────────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────────────────────

def safe_execute(func, label="", retries=3):
    """
    Retry wrapper for flaky Supabase/httpx connections.
    """
    for attempt in range(retries):
        try:
            return func()

        except (
            httpx.RemoteProtocolError,
            httpx.ReadTimeout,
            httpx.ConnectError,
        ) as e:

            wait = (attempt + 1) * 2

            print(
                f"  [retry {attempt+1}/{retries}] "
                f"{label} failed: {type(e).__name__}"
            )

            time.sleep(wait)

    raise Exception(f"Failed after retries: {label}")


# ──────────────────────────────────────────────────────────────────────────────
# SUPABASE HELPERS
# ──────────────────────────────────────────────────────────────────────────────

def upsert_school(name, school_type, catalog_url):

    def run():
        existing = (
            supabase.table("schools")
            .select("id")
            .eq("name", name)
            .execute()
        )

        if existing.data:
            return existing.data[0]["id"]

        result = (
            supabase.table("schools")
            .insert({
                "name": name,
                "type": school_type,
                "catalog_url": catalog_url,
            })
            .execute()
        )

        return result.data[0]["id"]

    return safe_execute(run, f"school {name}")


def upsert_program(school_id, name):

    def run():
        existing = (
            supabase.table("programs")
            .select("id")
            .eq("school_id", school_id)
            .eq("name", name)
            .execute()
        )

        if existing.data:
            return existing.data[0]["id"]

        result = (
            supabase.table("programs")
            .insert({
                "school_id": school_id,
                "name": name,
                "credential": "",
                "url": "",
            })
            .execute()
        )

        return result.data[0]["id"]

    return safe_execute(run, f"program {name}")


def upsert_course(program_id, code, name, description, prerequisites):

    def run():
        existing = (
            supabase.table("courses")
            .select("id")
            .eq("program_id", program_id)
            .eq("code", code)
            .execute()
        )

        if existing.data:
            return existing.data[0]["id"]

        result = (
            supabase.table("courses")
            .insert({
                "program_id": program_id,
                "code": code,
                "name": name,
                "description": description,
                "prerequisites": prerequisites,
            })
            .execute()
        )

        return result.data[0]["id"]

    return safe_execute(run, f"course {code}")


def upsert_program_course(program_id, course_id, position):

    def run():
        existing = (
            supabase.table("program_courses")
            .select("id")
            .eq("program_id", program_id)
            .eq("course_id", course_id)
            .execute()
        )

        if existing.data:
            return

        (
            supabase.table("program_courses")
            .insert({
                "program_id": program_id,
                "course_id": course_id,
                "position": position,
            })
            .execute()
        )

    safe_execute(run, f"program_course {course_id}")


# ──────────────────────────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────────────────────────

def main():

    print("Upserting school...")

    school_id = upsert_school(
        "Oregon State University",
        "Public University",
        "https://catalog.oregonstate.edu/courses/",
    )

    print(f"  school_id = {school_id}")

    program_cache = {}
    position_counter = {}

    print(f"\nLoading CSV: {CSV_FILE}")

    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = len(rows)

    print(f"Processing {total} rows...\n")

    inserted = 0
    skipped = 0
    errors = 0

    for i, row in enumerate(rows):

        try:

            dept_name = row["Program Name"].strip()
            course_code = row["Course Code"].strip()
            course_name = row["Course Name"].strip()
            description = row["Description"].strip()
            prerequisites = row["Prerequisites"].strip()

            if not course_code:
                skipped += 1
                continue

            # ──────────────────────────────────────────
            # PROGRAM
            # ──────────────────────────────────────────

            if dept_name not in program_cache:

                pid = upsert_program(
                    school_id,
                    dept_name,
                )

                program_cache[dept_name] = pid
                position_counter[pid] = 0

                print(f"  New program: {dept_name}")

            pid = program_cache[dept_name]

            # ──────────────────────────────────────────
            # COURSE
            # ──────────────────────────────────────────

            cid = upsert_course(
                pid,
                course_code,
                course_name,
                description,
                prerequisites,
            )

            # ──────────────────────────────────────────
            # LINK
            # ──────────────────────────────────────────

            position_counter[pid] += 1

            upsert_program_course(
                pid,
                cid,
                position_counter[pid],
            )

            inserted += 1

            # ──────────────────────────────────────────
            # THROTTLE
            # ──────────────────────────────────────────

            if (i + 1) % 100 == 0:
                print(
                    f"  [{i+1}/{total}] "
                    f"inserted={inserted} "
                    f"errors={errors}"
                )

                time.sleep(1)

        except Exception as e:

            errors += 1

            print(
                f"  ERROR row {i+1} "
                f"({row.get('Course Code', 'UNKNOWN')}): {e}"
            )

            time.sleep(2)

    print("\nDone!")
    print(f"Inserted: {inserted}")
    print(f"Skipped:  {skipped}")
    print(f"Errors:   {errors}")
    print(f"Programs: {len(program_cache)}")


if __name__ == "__main__":
    main()