"""
Kellogg Community College — Supabase Uploader with Cleanup
Reads kcc_courses.csv, cleans descriptions, fixes INEL codes, upserts to Supabase.

Cleanup:
  1. Strip "Share this Page Facebook..." trailing junk
  2. Strip "Course Learning Outcomes:..." trailing section
  3. Strip "Requisites:" section from description (move to prereqs if no prereqs)
  4. Fix blank Course Code for INEL courses (extract from Course Name)

Run:
    python3 kcc_supabase.py
"""

import csv
import os
import re
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "kcc_courses.csv"
SCHOOL_NAME = "Kellogg Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "http://catalog.kellogg.edu/"


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def clean_description(desc, prereqs):
    if not desc:
        return desc, prereqs

    # 1. Strip "Share this Page Facebook..." trailing junk
    desc = re.split(
        r"\s*Share this Page\b",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 2. Strip "Course Learning Outcomes:..." trailing section
    desc = re.split(
        r"\s*Course Learning Outcomes?\s*[:\-]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 3. Extract prereqs from "Requisites:" if not already set
    req_match = re.split(
        r"\s*(?:Requisites?|Prerequisites?)\s*[:\-]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )
    if len(req_match) > 1:
        desc = req_match[0].strip()
        if not prereqs:
            # Extract course codes from requisites text
            req_text = req_match[1].split(".")[0]
            codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", req_text)
            if codes:
                prereqs = ", ".join(clean(c) for c in codes)

    # 4. Strip "Additional Information:..." trailing section
    desc = re.split(
        r"\s*Additional Information\s*[:\-]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 5. Strip "General Education Requirement:..." trailing section
    desc = re.split(
        r"\s*General Education Requirement",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 6. Strip "Lab Fee" trailing mention
    desc = re.sub(r"\s*Lab Fee\s*$", "", desc, flags=re.IGNORECASE).strip()

    return clean(desc), clean(prereqs)


def fix_code_and_name(code, name):
    """Fix blank codes for INEL and other non-standard courses."""
    if code:
        return code, name

    # Try to extract code from name: "INEL 05010 - Electrical Safety"
    m = re.match(r"([A-Z]{2,6}\s+\d{3,5}[A-Z]?)\s*[\-\u2013]+\s*(.+)", name)
    if m:
        return clean(m.group(1)), clean(m.group(2))

    # Try "INEL05010 - Electrical Safety"
    m = re.match(r"([A-Z]{2,6}\d{3,5}[A-Z]?)\s*[\-\u2013]+\s*(.+)", name)
    if m:
        raw = m.group(1)
        # Insert space: "INEL05010" → "INEL 05010"
        fixed = re.sub(r"([A-Z]+)(\d+)", r"\1 \2", raw)
        return clean(fixed), clean(m.group(2))

    return code, name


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


def upsert_course(program_id, code, name, desc, prereqs):
    if not code:
        return
    res = (
        supabase.table("courses")
        .select("id")
        .eq("program_id", program_id)
        .eq("code", code)
        .execute()
    )
    data = {
        "name":          name,
        "description":   desc,
        "prerequisites": prereqs,
    }
    if res.data:
        supabase.table("courses").update(data).eq("id", res.data[0]["id"]).execute()
    else:
        supabase.table("courses").insert({
            "program_id": program_id,
            "code":       code,
            "url":        CATALOG_URL,
            **data,
        }).execute()


def main():
    print(f"Reading {CSV_FILE}...")
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"  {len(rows):,} rows loaded")

    # Cleanup pass
    print("\nCleaning up descriptions and codes...")
    cleaned = []
    fixed_codes = 0
    for row in rows:
        code  = row["Course Code"].strip()
        name  = row["Course Name"].strip()
        desc  = row["Description"].strip()
        prereqs = row["Prerequisites"].strip()

        # Fix blank codes
        new_code, new_name = fix_code_and_name(code, name)
        if not code and new_code:
            fixed_codes += 1

        # Clean description
        new_desc, new_prereqs = clean_description(desc, prereqs)

        cleaned.append({
            "School Name":   row["School Name"],
            "Type":          row["Type"],
            "Program Name":  row["Program Name"].strip() or "General",
            "Credential":    row["Credential"].strip(),
            "Course Code":   new_code,
            "Course Name":   new_name,
            "Description":   new_desc,
            "Prerequisites": new_prereqs,
        })

    print(f"  Fixed {fixed_codes} blank course codes")
    print(f"  Ready to upload {len(cleaned):,} courses")

    # Upsert to Supabase
    print("\nUpserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}")

    # Group by program
    programs: dict[str, list] = {}
    for row in cleaned:
        programs.setdefault(row["Program Name"], []).append(row)
    print(f"  {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total_upserted = 0
    skipped = 0

    for i, (prog_name, courses) in enumerate(programs.items(), 1):
        print(f"[{i:3d}/{len(programs)}] {prog_name or 'General'} ({len(courses)} courses)...",
              end=" ", flush=True)
        try:
            if prog_name not in program_cache:
                program_cache[prog_name] = upsert_program(school_id, prog_name)
            program_id = program_cache[prog_name]

            for row in courses:
                if not row["Course Code"]:
                    skipped += 1
                    continue
                upsert_course(
                    program_id,
                    row["Course Code"],
                    row["Course Name"],
                    row["Description"],
                    row["Prerequisites"],
                )
                total_upserted += 1

            print(f"{len(courses)} upserted")
            time.sleep(0.2)

        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total_upserted:,} courses upserted, {skipped} skipped (no code).")


if __name__ == "__main__":
    main()