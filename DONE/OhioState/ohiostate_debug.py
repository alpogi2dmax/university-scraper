import requests
import json

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
    "Referer": "https://classes.osu.edu/",
})

TERM = "1262"

# Check filters for subject list
resp = SESSION.get(
    "https://content.osu.edu/v2/classes/search",
    params={"q": "", "campus": "col", "term": TERM, "p": 1, "pageSize": 1},
    timeout=15
)
data = resp.json()
top = data.get("data", {})

# Print filters to find subject list
print("=== Filters ===")
for f in top.get("filters", []):
    items = f.get("items", [])
    print(f"  {f['slug']}: {len(items)} items")
    for item in items[:3]:
        print(f"    {item}")

# Print first course structure
print("\n=== First course (full) ===")
courses = top.get("courses", top.get("classes", []))
print(f"courses key count: {len(courses)}")
if courses:
    print(json.dumps(courses[0], indent=2)[:2000])