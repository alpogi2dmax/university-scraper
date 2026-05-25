"""
Greenville Technical College — Supabase Uploader
Reads gvltec_courses.csv and upserts to Supabase.

Minimal cleanup needed — descriptions are already clean from the scraper.

Run:
    python3 gvltec_supabase.py
"""

import csv, os, re, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "gvltec_courses.csv"
SCHOOL_NAME = "Greenville Technical College"
SCHOOL_TYPE = "Technical College"
CATALOG_URL = "https://catalog.gvltec.edu/course-descriptions/"


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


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

    programs: dict[str, list] = {}
    for row in rows:
        prog = row["Program Name"].strip() or "General"
        programs.setdefault(prog, []).append(row)

    print(f"  {len(programs)} programs\n")

    print("Upserting school...")
    school_id = upsert_school()
    print(f"  school_id = {school_id}\n")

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
                code = row["Course Code"].strip()
                if not code: continue
                upsert_course(pid, code,
                              row["Course Name"].strip(),
                              row["Description"].strip(),
                              row["Prerequisites"].strip())
                total += 1
            print(f"{len(courses)} upserted")
            time.sleep(0.2)
        except Exception as e:
            print(f"ERROR — {e}")
            time.sleep(2)

    print(f"\nDone! {total:,} courses upserted to Supabase.")


if __name__ == "__main__":
    main()