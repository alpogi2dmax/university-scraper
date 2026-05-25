python3 -c "
import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

async def test():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False, args=['--disable-blink-features=AutomationControlled'])
        context = await browser.new_context(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        await context.add_init_script(\"Object.defineProperty(navigator, 'webdriver', {get: () => undefined})\")
        page = await context.new_page()
        await page.goto('https://reg.msu.edu/Courses/Request.aspx', wait_until='networkidle')
        await asyncio.sleep(2)
        await page.select_option(\"select[name='ctl00\$MainContent\$ddlSubjectCode']\", 'AAAS')
        await asyncio.sleep(0.3)
        await page.click(\"input[name='ctl00\$MainContent\$btnSubmit']\")
        await page.wait_for_load_state('networkidle')
        await asyncio.sleep(1)
        html = await page.content()
        soup = BeautifulSoup(html, 'html.parser')
        h3 = soup.find_all('h3')[1]  # AAAS 200
        print(f'h3 text: {h3.get_text()[:50]}')
        print(f'h3.parent tag: {h3.parent.name} class={h3.parent.get(\"class\")}')
        print(f'h3.parent.parent tag: {h3.parent.parent.name} class={h3.parent.parent.get(\"class\")}')
        # Print siblings of h3.parent
        print(\"\\nSiblings of h3.parent:\")
        sib = h3.parent.next_sibling
        count = 0
        while sib and count < 6:
            if hasattr(sib, 'name') and sib.name:
                print(f'  <{sib.name}> class={sib.get(\"class\")} | {sib.get_text(strip=True)[:50]}')
                count += 1
            sib = sib.next_sibling
        await browser.close()

asyncio.run(test())
"