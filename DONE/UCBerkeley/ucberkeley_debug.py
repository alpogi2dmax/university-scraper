import requests, json

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0", "Content-Type": "application/json",
    "Accept": "application/json", "Accept-Encoding": "identity",
    "Origin": "https://undergraduate.catalog.berkeley.edu",
    "Referer": "https://undergraduate.catalog.berkeley.edu/",
})

BASE, CATALOG_ID = "https://app.coursedog.com/api/v1/cm/ucberkeley_peoplesoft", "IiU0X4phYTcf0MnvC8yj"

# Look up course ID 1042681 directly
url = f"{BASE}/courses/search/%24filters?catalogId={CATALOG_ID}&skip=0&limit=200&subjectCode=COMPSCI"
data = session.post(url, json={}).json()

# Build id->code map from what we have
id_to_code = {}
for c in data.get("data", []):
    sid = c.get("sisId") or c.get("institutionId") or c.get("courseGroupId")
    code = c["customFields"].get("catalogCourseCode", "")
    if sid and code:
        id_to_code[sid] = code

print("Sample id->code mappings:")
for k, v in list(id_to_code.items())[:10]:
    print(f"  {k} -> {v}")

# Check if 1042681 is in there
print(f"\n1042681 -> {id_to_code.get('1042681', 'NOT FOUND')}")

# Also check the courseGroupId field specifically
for c in data.get("data", []):
    print(f"\ncourseGroupId={c.get('courseGroupId')} sisId={c.get('sisId')} institutionId={c.get('institutionId')} code={c['customFields'].get('catalogCourseCode')}")
    break