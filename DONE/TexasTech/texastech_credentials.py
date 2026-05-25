"""
Fetch program names for credential cleanup schools.
Run: python3 fetch_programs.py
"""

import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOLS = [
    "University of Houston",
    "Texas Tech University",
    "University of North Texas",
    "University of Texas at Arlington",
    "University of Utah",
    "University of Vermont",
    "University of Virginia",
    "Virginia Tech",
]

for school_name in SCHOOLS:
    res = supabase.table("schools").select("id").eq("name", school_name).execute()
    if not res.data:
        print(f"\n# {school_name} — NOT FOUND IN DB")
        continue
    school_id = res.data[0]["id"]
    res = supabase.table("programs").select("name, credential").eq("school_id", school_id).order("name").execute()
    programs = res.data
    print(f"\n# {school_name} ({len(programs)} programs)")
    for p in programs:
        cred = p.get("credential") or ""
        print(f"  [{cred:10s}] {p['name']}")