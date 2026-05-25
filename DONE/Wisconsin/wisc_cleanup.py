"""
UW-Madison Supabase Cleanup Script
Fixes courses where name is empty and code contains the full
"CODE — NAME" string (e.g. cross-listed courses).

Pattern to fix:
  code = "AFROAMER/​AMER IND/​ASIAN AM 102 — INTRODUCTION TO ..."
  name = ""

After fix:
  code = "AFROAMER/AMER IND/ASIAN AM 102"
  name = "Introduction To ..."

Only touches rows where name is empty AND code contains ' — '.
Rows that are already correct (name populated) are skipped.
"""

import os
import re
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

# UW-Madison school name — adjust if stored differently
SCHOOL_NAME = "University of Wisconsin-Madison"

ZERO_WIDTH_SPACE = "\u200b"


def clean(text):
    if not text:
        return ""
    text = text.replace(ZERO_WIDTH_SPACE, "")
    return re.sub(r"\s+", " ", text).strip()


def get_uwmadison_school_id():
    res = supabase.table("schools").select("id").eq("name", SCHOOL_NAME).execute()
    if not res.data:
        raise ValueError(f"School not found: {SCHOOL_NAME}")
    return res.data[0]["id"]


def get_program_ids(school_id):
    res = supabase.table("programs").select("id").eq("school_id", school_id).execute()
    return [r["id"] for r in res.data]


def fetch_bad_courses(program_ids):
    """Fetch all courses with empty name, in batches per program."""
    bad = []
    for prog_id in program_ids:
        res = (
            supabase.table("courses")
            .select("id, code, name")
            .eq("program_id", prog_id)
            .eq("name", "")
            .execute()
        )
        for row in res.data:
            if " — " in row["code"] or " \u2014 " in row["code"]:
                bad.append(row)
    return bad


def split_code_name(raw_code):
    """
    Split 'AFROAMER/​AMER IND 102 — INTRODUCTION TO ...' into
    ('AFROAMER/AMER IND 102', 'Introduction To ...')
    """
    # Normalize em-dash variants and zero-width spaces
    raw_code = raw_code.replace(ZERO_WIDTH_SPACE, "").replace("\u2014", "—")

    if " — " not in raw_code:
        return None, None

    parts = raw_code.split(" — ", 1)
    code = clean(parts[0])
    name = clean(parts[1]).title()  # Title-case the name to match good rows

    return code, name


def main():
    print(f"Connecting to Supabase...")
    school_id = get_uwmadison_school_id()
    print(f"School ID: {school_id}")

    program_ids = get_program_ids(school_id)
    print(f"Found {len(program_ids)} programs")

    print("Fetching courses with empty name...")
    bad_courses = fetch_bad_courses(program_ids)
    print(f"Found {len(bad_courses)} courses to fix\n")

    if not bad_courses:
        print("Nothing to fix!")
        return

    fixed   = 0
    skipped = 0
    errors  = 0

    for row in bad_courses:
        raw_code = row["code"]
        code, name = split_code_name(raw_code)

        if not code or not name:
            print(f"  SKIP (can't parse): {raw_code[:80]}")
            skipped += 1
            continue

        print(f"  FIX  {code[:50]:50s} → {name[:40]}")
        try:
            supabase.table("courses").update(
                {"code": code, "name": name}
            ).eq("id", row["id"]).execute()
            fixed += 1
        except Exception as e:
            print(f"  ERROR updating {row['id']}: {e}")
            errors += 1

    print(f"\nDone. {fixed} fixed, {skipped} skipped, {errors} errors.")


if __name__ == "__main__":
    main()