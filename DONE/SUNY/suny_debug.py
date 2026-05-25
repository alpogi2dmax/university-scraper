from dotenv import load_dotenv
from supabase import create_client
import os

load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

res = supabase.table("schools").select("id").eq("name", "Stony Brook University").execute()
if res.data:
    school_id = res.data[0]["id"]
    progs = supabase.table("programs").select("name").eq("school_id", school_id).execute()
    codes = sorted(set(p["name"] for p in progs.data))
    print(f"Found {len(codes)} programs:")
    for c in codes:
        print(f'  "{c}": "",')
else:
    print("School not found")