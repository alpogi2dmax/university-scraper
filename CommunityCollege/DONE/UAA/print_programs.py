"""
Print all programs for CCA, PCCUA, and UAA so we can build credential maps.
Run:
    python3 print_programs.py
"""

import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

SCHOOLS = [
    ("f2cdf832-e76e-4d7e-8da5-46471a9bf015", "Community College of Aurora"),
    ("c7ef4130-445e-4d76-9222-3d916dfbf6d1", "Phillips Community College of the University of Arkansas"),
    ("68919d3d-8c72-423f-b46a-d996774a335e", "University of Alaska Anchorage"),
]

for school_id, school_name in SCHOOLS:
    res = supabase.table("programs").select("name, credential").eq(
        "school_id", school_id
    ).order("name").execute()
    programs = res.data
    print(f"\n{'='*60}")
    print(f"{school_name} ({len(programs)} programs)")
    print(f"{'='*60}")
    for p in programs:
        cred = p.get("credential") or ""
        print(f'    "{p["name"]}": "{cred}",')