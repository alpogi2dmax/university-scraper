import requests
from bs4 import BeautifulSoup
import re

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0"})

resp = SESSION.get("https://und-public.courseleaf.com/undergraduateacademicinformation/departmentalcoursesprograms/accountancy/", timeout=30)
soup = BeautifulSoup(resp.text, "html.parser")

print(f"Status: {resp.status_code}")
print(f"courseblocks: {len(soup.find_all('div', class_='courseblock'))}")

# Print first 2 course blocks raw HTML
for block in soup.find_all("div", class_="courseblock")[:2]:
    print("\n" + "="*60)
    print(block.prettify()[:1500])