"""Debug: check COMP page prereq structure"""
import requests
from bs4 import BeautifulSoup
import re

URL = "https://catalog.unc.edu/courses/comp/"
resp = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
print(f"Status: {resp.status_code}, len: {len(resp.text)}")
soup = BeautifulSoup(resp.text, "html.parser")
content = soup.select_one("div#textcontainer") or soup.find("main")

blocks = content.select("div.courseblock") if content else []
print(f"courseblocks: {len(blocks)}")

# Show first block that has Requisites
for b in blocks[:10]:
    txt = b.get_text(" ").replace("\xa0"," ")
    if "Requisites" in txt or "Prerequisite" in txt:
        print(f"\n--- Block with prereqs ---")
        print(f"Full block text: {txt[:300]!r}")
        print(f"\nAll div.noindent children:")
        for d in b.select("div.noindent"):
            cls = d.get("class",[])
            dtxt = d.get_text(" ").replace("\xa0"," ").strip()
            print(f"  cls={cls} | text={dtxt[:100]!r}")
            # Show children
            for child in d.children:
                if hasattr(child, "name"):
                    print(f"    child <{child.name}> cls={child.get('class',[])} | {child.get_text().strip()[:80]!r}")
        break