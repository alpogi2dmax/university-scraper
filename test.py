import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.environ["SUPABASE_URL"]
key = os.environ["SUPABASE_KEY"]

print(f"URL: {url}")
print(f"Key starts with: {key[:20]}...")

supabase = create_client(url, key)

# Simplest possible query
res = supabase.table("schools").select("*").execute()
print(res)