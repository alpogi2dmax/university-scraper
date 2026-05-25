"""Print all programs for CWI, Kauai CC, and Manhattan Tech."""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOLS = [
    ("4491d775-e1d3-48f7-aee7-2a038c15a504", "College of Western Idaho"),
    ("d8cfc958-5c62-40d8-a903-69f4340a7851", "Kauai Community College"),
    ("9e1aa7c5-b984-417c-a85c-c0fb71d8ab47", "Manhattan Area Technical College"),
]

for school_id, school_name in SCHOOLS:
    res = supabase.table("programs").select("name, credential").eq(
        "school_id", school_id
    ).order("name").execute()
    print(f"\n{'='*60}")
    print(f"{school_name} ({len(res.data)} programs)")
    print(f"{'='*60}")
    for p in res.data:
        print(f'    "{p["name"]}": "",')