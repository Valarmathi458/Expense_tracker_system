import asyncio
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        print("Navigating to login...")
        await page.goto("http://127.0.0.1:5000/login")
        await page.fill('input[name="email"]', "test@example.com")
        await page.fill('input[name="password"]', "password")
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/dashboard*")
        
        print("Logged in. Navigating to Add Expense...")
        await page.goto("http://127.0.0.1:5000/expenses/add")
        
        print("Switching to Automatic (Scan)...")
        # Click the radio button label.
        await page.evaluate("""() => {
            document.querySelectorAll('input[name="entry_mode"]').forEach(r => {
                if(r.value === 'auto') {
                    r.click();
                }
            });
        }""")
        
        # Wait a moment for UI to switch.
        await page.wait_for_timeout(1000)

        print("Uploading receipt...")
        # Playwright can easily set input[type="file"]
        await page.set_input_files('input#expense-receipt-upload', 'test_receipt.jpg')

        print("Waiting for OCR loading to disappear...")
        # Handle the fetch logic implicitly by waiting for the Title/Amount fields to populate 
        # (Assuming the placeholder changes or value populates). OR we can wait for the loading spinner to disappear.
        await page.wait_for_selector('div#ocr-loading.d-none', state='attached', timeout=10000)
        
        title_val = await page.input_value('input#title')
        amount_val = await page.input_value('input#amount')
        date_val = await page.input_value('input#date-auto')

        print(f"RESULTS:")
        print(f"Title: '{title_val}'")
        print(f"Amount: '{amount_val}'")
        print(f"Date: '{date_val}'")

        await browser.close()

asyncio.run(run())
