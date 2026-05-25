"""
Metropolitan Community College (Omaha NE) — Supabase Uploader with Cleanup
Reads mcc_courses.csv, cleans descriptions, upserts to Supabase.

Cleanup:
  1. Strip "Lecture Hours: N Lab Hours:..." metadata block
  2. Strip "Course Objectives ..." trailing section
  3. Strip "Variable Credits" prefix
  4. Strip "View Class Schedule" trailing text
  5. Strip "Note: ..." trailing notes (keep if short, strip if after main desc)
  6. Extract prereqs from "Pre/Corequisite: ..." inline text

Run:
    python3 mcc_supabase.py
"""

import csv, os, re, time
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase    = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
CSV_FILE    = "mcc_courses.csv"
SCHOOL_NAME = "Metropolitan Community College"
SCHOOL_TYPE = "Community College"
CATALOG_URL = "https://mycatalog.mccneb.edu/"


def clean(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def clean_description(desc, existing_prereqs):
    if not desc:
        return desc, existing_prereqs

    prereqs = existing_prereqs

    # 1. Strip "Variable Credits" prefix
    desc = re.sub(r"^Variable Credits\s*", "", desc, flags=re.IGNORECASE).strip()

    # 2. Strip "View Class Schedule" trailing
    desc = re.split(r"\s*View Class Schedule\b", desc, flags=re.IGNORECASE)[0].strip()

    # 3. Strip "Lecture Hours: N Lab Hours:..." metadata block
    desc = re.split(
        r"\s*Lecture Hours?\s*:\s*[\d\.]+",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 4. Strip "Course Objectives ..." trailing section
    desc = re.split(
        r"\s*Course Objectives?\s*\n?",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 5. Extract prereqs from "Pre/Corequisite: (1) ACCT 1100..." if not already set
    precoreq_m = re.search(
        r"\bPre/?Corequisite\s*[:\-]\s*\(?\d?\)?\s*([A-Z][\w\s\d,]+?)(?:\s+(?:Lecture|Lab|Course|Note|with a grade|must be)\b|$)",
        desc, flags=re.IGNORECASE
    )
    if precoreq_m and not prereqs:
        req_text = precoreq_m.group(1).strip()
        codes = re.findall(r"\b([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\b", req_text)
        if codes:
            prereqs = ", ".join(clean(c) for c in codes)

    # 6. Strip "Pre/Corequisite: ..." from description
    desc = re.split(
        r"\s*\bPre/?Corequisite\s*[:\-]",
        desc, maxsplit=1, flags=re.IGNORECASE
    )[0].strip()

    # 7. Strip "Prerequisites: ..." from description if prereqs already set
    if prereqs:
        desc = re.split(
            r"\s*\bPrerequisites?\s*[:\-]",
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

    print("\nSample after cleanup:")
    for r in [c for c in cleaned if c["Description"]][:3]:
        print(f"  {r['Course Code']:12s} | {r['Course Name'][:35]}")
        print(f"    desc: {r['Description'][:120]}")
        print(f"    prereqs: {r['Prerequisites'] or '-'}")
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
        print(f"[{i:3d}/{len(programs)}] {prog_name or 'General'} ({len(courses)} courses)...",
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