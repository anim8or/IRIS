# email_browser.py
from playwright.sync_api import sync_playwright
import sys

def openEmail (email, password):
    with sync_playwright() as p:
        browser = p.firefox.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # Go to Outlook site and click "Sign in"
        page.goto("https://www.microsoft.com/en-us/microsoft-365/outlook/email-and-calendar-software-microsoft-outlook")
        with page.expect_popup() as popup_info:
            page.locator('#action-oc5b26').click()
        login_page = popup_info.value

        profile_hint = email.split("@")[0].split(".")[0]

        login_page.get_by_role("textbox", name="Enter your email, phone, or").fill(email)
        login_page.get_by_role("button", name="Next").click()
        login_page.get_by_role("textbox", name=f"Enter the password for {profile_hint}.").fill(password)
        login_page.keyboard.press("Enter")

        # Optional: try to click "Sign in" or "No" if they appear
        try:
            login_page.get_by_role("button", name="Sign in").click()
        except:
            pass

        try:
            login_page.get_by_role("button", name="No").click()
        except:
            pass

        print("Logged into Outlook. Close this window manually when done.")
        input("Press Enter to exit and close the browser...")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 email_browser.py <email> <password>")
        sys.exit(1)

    email_arg = sys.argv[1]
    password_arg = sys.argv[2]

    openEmail(email_arg, password_arg)
