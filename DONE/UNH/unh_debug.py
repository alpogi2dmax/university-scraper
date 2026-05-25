import requests
from bs4 import BeautifulSoup
import re

resp = requests.get(
    "https://catalog.unh.edu/undergraduate/course-descriptions/acc/",
    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
    timeout=15
)
print(f"Status: {resp.status_code}, len: {len(resp.text)}")
soup = BeautifulSoup(resp.text, "html.parser")

# Check courseblock
blocks = soup.select("div.courseblock")
print(f"div.courseblock: {len(blocks)}")

# Check all div classes
print("\nAll div classes (first 20 with classes):")
for d in soup.find_all("div", limit=100):
    cls = d.get("class", [])
    if cls:
        txt = d.get_text().strip()[:60]
        print(f"  {cls} | {txt!r}")

# Check for strong tags with course codes
print("\nStrong tags with course codes:")
for s in soup.find_all("strong")[:10]:
    print(f"  {s.get_text()[:60]!r} parent=<{s.parent.name}>")