"""
Bunker Hill Community College — Supabase Uploader with Cleanup
Reads bhcc_courses.csv, cleans descriptions, extracts prereqs, upserts to Supabase.

Cleanup:
  1. Strip "Print (opens a new window) Help (opens a new window)" trailing junk
  2. Extract "Prerequisites X, Y" → prereqs field
  3. Strip "Gen. Ed. Course ... Credits: N" metadata from description
  4. Strip "Corequisites / Pre/Corequisites" info
  5. Strip "Class Meets ...", "Notes ...", "Additional expenses..." noise

Run:
    python3 bhcc_supabase.py
"""

import csv
import os
import re
import time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "bhcc_courses.csv"
SCHOOL_NAME = "Bunker Hill Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://bhcc.catalog.acalog.com/"


def clean(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def clean_description(desc, existing_prereqs):
    if not desc:
        return desc, existing_prereqs

    prereqs = existing_prereqs

    # 1. Strip "Print (opens a new window) Help (opens a new window)" and everything after
    desc = re.split(r"\s*Print\s*\(opens a new window\)", desc, flags=re.IGNORECASE)[0].strip()

    # 2. Extract prereqs from "Prerequisites X" section if not already set
    # Pattern: "Prerequisites ACC-101" or "Prerequisites ACC-101 and ENG-095"
    prereq_match = re.search(
        r"\bPrerequisites?\s+([A-Z][\w\s\-,/\.]+?)(?:\s+Gen\.?\s+Ed\.|\s+Corequisite|\s+Pre/|\s+Class\s+Meets|\s+Notes|\s+Credits|$)",
        desc, flags=re.IGNORECASE
    )
    if prereq_match and not prereqs:
        prereq_text = prereq_match.group(1).strip()
        # Extract course codes like ACC-101, ENG-095, AHE-110
        codes = re.findall(r"\b([A-Z]{2,6}[\-\s]\d{3,4}[A-Z]?)\b", prereq_text)
        if codes:
            prereqs = ", ".join(clean(c) for c in codes)

    # 3. Strip "Prerequisites ..." section from description
    desc = re.split(
        r"\s*\bPrerequisites?\s+",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 4. Strip "Pre/Corequisites ..." section
    desc = re.split(
        r"\s*\bPre/Corequisites?\s+",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 5. Strip "Corequisites ..." section
    desc = re.split(
        r"\s*\bCorequisites?\s+",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 6. Strip "Gen. Ed. Course ..." metadata
    desc = re.split(
        r"\s*Gen\.?\s+Ed\.?\s+Course\b",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 7. Strip "Class Meets ..." section
    desc = re.split(
        r"\s*Class\s+Meets\b",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 8. Strip "Notes ..." section
    desc = re.split(
        r"\s*\bNotes\b\s+[A-Z]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 9. Strip "Credits: N" trailing
    desc = re.sub(r"\s*Credits?\s*:\s*\d+\.?\d*\s*$", "", desc, flags=re.IGNORECASE).strip()

    # 10. Strip "Additional expenses may include..."
    desc = re.split(
        r"\s*Additional expenses may include",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 11. Strip "A minimum grade of..." trailing
    desc = re.split(
        r"\s*A minimum grade of [A-Z][+-]? must be earned",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 12. Strip "A grade of X or better in this course is required..."
    desc = re.split(
        r"\s*A grade of [A-Z][+-]? or better in this course",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    return clean(desc), clean(prereqs)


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
    print("\nCleaning descriptions and extracting prereqs...")
    cleaned = []
    for row in rows:
        desc, prereqs = clean_description(
            row["Description"].strip(),
            row["Prerequisites"].strip()
        )
        cleaned.append({
            "School Name":   row["School Name"],
            "Type":          row["Type"],
            "Program Name":  row["Program Name"].strip() or "General",
            "Credential":    row["Credential"].strip(),
            "Course Code":   row["Course Code"].strip(),
            "Course Name":   row["Course Name"].strip(),
            "Description":   desc,
            "Prerequisites": prereqs,
        })

    print(f"  {len(cleaned):,} courses ready")

    # Preview sample
    print("\nSample after cleanup:")
    for r in cleaned[:3]:
        print(f"  {r['Course Code']:10s} | {r['Course Name'][:35]:35s}")
        print(f"    desc:    {r['Description'][:100]}")
        print(f"    prereqs: {r['Prerequisites'] or '-'}")

    print()

    # Upsert to Supabase
    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}")

    programs: dict[str, list] = {}
    for row in cleaned:
        programs.setdefault(row["Program Name"], []).append(row)
    print(f"  {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total_upserted = 0

    for i, (prog_name, courses) in enumerate(programs.items(), 1):
        print(f"[{i:3d}/{len(programs)}] {prog_name or 'General'} ({len(courses)} courses)...",
              end=" ", flush=True)
        try:
            if prog_name not in program_cache:
                program_cache[prog_name] = upsert_program(school_id, prog_name)
            program_id = program_cache[prog_name]

            for row in courses:
                if not row["Course Code"]:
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

    print(f"\nDone! {total_upserted:,} courses upserted to Supabase.")


if __name__ == "__main__":
    main()