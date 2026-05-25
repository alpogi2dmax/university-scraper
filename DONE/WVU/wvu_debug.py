import requests
from bs4 import BeautifulSoup
import re

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0"})

# Try graduate catalog which may have subject index
urls = [
    "http://catalog.wvu.edu/graduate/courses/",
    "http://catalog.wvu.edu/undergraduate/programsaz/",
    "http://catalog.wvu.edu/undergraduate/programs/",
]

for url in urls:
    resp = SESSION.get(url, timeout=30)
    soup = BeautifulSoup(resp.text, "html.parser")
    subjects = {}
    
    # Look for links with (CODE) pattern
    for a in soup.find_all("a"):
        text = a.get_text(strip=True)
        m = re.match(r"^(.+?)\s*\(([A-Z][A-Z&/]{0,6})\)\s*$", text)
        if m:
            subjects[m.group(2)] = m.group(1).strip()
    
    # Also look for text nodes
    for tag in soup.find_all(["p","li","td","span"]):
        text = tag.get_text(strip=True)
        m = re.match(r"^(.+?)\s*\(([A-Z][A-Z&/]{0,6})\)\s*$", text)
        if m and len(m.group(1)) > 2:
            subjects[m.group(2)] = m.group(1).strip()

    print(f"\n{url}: {len(subjects)} subjects")
    for code, name in sorted(subjects.items())[:20]:
        print(f'  "{code}": "{name}",')