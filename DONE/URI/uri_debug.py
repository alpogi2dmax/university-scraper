import requests
from bs4 import BeautifulSoup

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0"})
BASE = "https://web.uri.edu"

to_test = {
    "Electrical Eng":    f"{BASE}/ecbe/academics/course-descriptions-ele/",
    "French":            f"{BASE}/languages/academics/french/course-descriptions/",
    "German":            f"{BASE}/languages/academics/german/course-descriptions/",
    "Spanish":           f"{BASE}/languages/academics/spanish/course-descriptions/",
    "Chinese":           f"{BASE}/languages/academics/chinese/course-descriptions/",
    "Marine Biology":    f"{BASE}/bio/academics/marine-biology/course-descriptions/",
    "Music":             f"{BASE}/music/academics/course-descriptions/",
    "Natural Resources": f"{BASE}/nrs/academics/course-descriptions/",
    "Nursing":           f"{BASE}/nursing/academics/course-descriptions/",
    "Oceanography":      f"{BASE}/gso/academics/course-descriptions/",
    "Dance":             f"{BASE}/theatre/academics/dance-course-descriptions/",
    "Economics":         f"{BASE}/cba/economics/courses/",
    "Env Sciences":      f"{BASE}/nrs/academics/environmental-sciences/course-descriptions/",
    "Food Sci":          f"{BASE}/nrs/academics/fsn/course-descriptions/",
    "Animal Vet":        f"{BASE}/cels/animalvet/courses/",
    "Biochemistry":      f"{BASE}/cels/biochemistry/courses/",
    "ISE":               f"{BASE}/egr/academics/ise/course-descriptions/",
    "Library":           f"{BASE}/graduate-school/lsc/course-descriptions/",
    "Social Work":       f"{BASE}/ssw/courses/",
}

for dept, url in to_test.items():
    try:
        resp = SESSION.get(url, timeout=20, allow_redirects=True)
        soup = BeautifulSoup(resp.text, "html.parser")
        blocks = len(soup.find_all("div", class_="uri-kuali-course"))
        print(f"{dept:25s} {resp.status_code} kuali={blocks:3d}  {resp.url[-60:]}")
    except Exception as e:
        print(f"{dept:25s} ERR: {e}")