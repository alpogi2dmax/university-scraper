"""
Santa Fe Community College — Supabase Uploader
Reads sfcc_courses.csv and upserts to Supabase.

Cleanup:
  1. Strip "Offered: ... N lecture/lab hours." trailing metadata
  2. Strip "Corequisite(s): ..." sections
  3. Strip "Graded: Pass/Fail." trailing
  4. Strip "May be taken twice..." notices
  5. Strip "Permission required." trailing

Run:
    python3 sfcc_supabase.py
"""

import csv, os, re, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "sfcc_courses.csv"
SCHOOL_NAME = "Santa Fe Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://catalog.sfcc.edu/"


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def clean_description(desc, prereqs):
    if not desc:
        return desc, prereqs

    # 1. Strip "Corequisite(s): ..." section
    desc = re.split(
        r"\s*Corequisite(?:s|\(s\))?\s*[:\-]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 2. Strip "Offered: Fall and Spring. N lecture hours." trailing
    desc = re.sub(
        r"\s*Offered\s*[:\-]?\s*[^.]+\.\s*(?:\w+[\w\s,]+hours?\.?\s*)*$",
        "", desc, flags=re.IGNORECASE
    ).strip()

    # 3. Strip "N lecture hours." / "N lab hours." trailing
    desc = re.sub(
        r"\s*(?:One|Two|Three|Four|\d+(?:\.\d+)?)\s+(?:lecture|lab|credit)\s+hours?\.?\s*$",
        "", desc, flags=re.IGNORECASE
    ).strip()

    # 4. Strip "Graded: Pass/Fail." trailing
    desc = re.sub(r"\s*Graded\s*[:\-]\s*[^.]+\.\s*$", "", desc, flags=re.IGNORECASE).strip()

    # 5. Strip "May be taken twice..." notices
    desc = re.sub(r"\s*May be taken [^.]+\.\s*", "", desc, flags=re.IGNORECASE).strip()

    # 6. Strip "Permission required." trailing
    desc = re.sub(r"\s*Permission required\.?\s*$", "", desc, flags=re.IGNORECASE).strip()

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
    name = name or "General"
    res = (supabase.table("programs").select("id")
           .eq("school_id", school_id).eq("name", name).execute())
    if res.data:
        return res.data[0]["id"]
    res = supabase.table("programs").insert(
        {"school_id": school_id, "name": name, "credential": "", "url": CATALOG_URL}
    ).execute()
    return res.data[0]["id"]


def upsert_course(program_id, code, name, desc, prereqs):
    if not code:
        return
    res = (supabase.table("courses").select("id")
           .eq("program_id", program_id).eq("code", code).execute())
    data = {"name": name, "description": desc, "prerequisites": prereqs}
    if res.data:
        supabase.table("courses").update(data).eq("id", res.data[0]["id"]).execute()
    else:
        supabase.table("courses").insert(
            {"program_id": program_id, "code": code, "url": CATALOG_URL, **data}
        ).execute()


def main():
    print(f"Reading {CSV_FILE}...")
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"  {len(rows):,} rows loaded")

    print("\nCleaning descriptions...")
    cleaned = []
    for row in rows:
        desc, prereqs = clean_description(
            row["Description"].strip(), row["Prerequisites"].strip()
        )
        cleaned.append({
            "Program Name":  row["Program Name"].strip() or "General",
            "Course Code":   row["Course Code"].strip(),
            "Course Name":   row["Course Name"].strip(),
            "Description":   desc,
            "Prerequisites": prereqs,
        })
    print(f"  {len(cleaned):,} courses ready")

    print("\nSample:")
    for r in [c for c in cleaned if c["Description"]][:3]:
        print(f"  {r['Course Code']:12s} | {r['Course Name'][:35]}")
        print(f"    desc: {r['Description'][:100]}")
    print()

    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}")

    programs: dict[str, list] = {}
    for row in cleaned:
        programs.setdefault(row["Program Name"], []).append(row)
    print(f"  {len(programs)} programs\n")

    program_cache: dict[str, str] = {}
    total = 0

    for i, (prog_name, courses) in enumerate(programs.items(), 1):
        print(f"[{i:3d}/{len(programs)}] {prog_name} ({len(courses)} courses)...",
              end=" ", flush=True)
        try:
            if prog_name not in program_cache:
                program_cache[prog_name] = upsert_program(school_id, prog_name)
            pid = program_cache[prog_name]
            for row in courses:
                if not row["Course Code"]: continue
                upsert_course(pid, row["Course Code"], row["Course Name"],
                              row["Description"], row["Prerequisites"])
                total += 1
            print(f"{len(courses)} upserted")
            time.sleep(0.2)
        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total:,} courses upserted to Supabase.")


if __name__ == "__main__":
    main()