import sys
import os
import time
import subprocess
import platform
import webbrowser
import configparser
from pathlib import Path
from datetime import datetime, timedelta
from shutil import which

from PyQt5 import QtWidgets, uic
from PyQt5.QtGui import QPixmap, QFont, QFontMetrics

from email_browser import openEmail

def launch_email_browser(email, password):
    script_path = Path(__file__).parent / "email_browser.py"

    if platform.system() == "Windows":
        # Windows: Use DETACHED_PROCESS to fully decouple
        DETACHED_PROCESS = 0x00000008
        subprocess.Popen(
            [sys.executable, str(script_path), email, password],
            creationflags=DETACHED_PROCESS,
            close_fds=True
        )
    else:
        # Linux/macOS: Use preexec_fn=os.setsid to detach
        subprocess.Popen(
            [sys.executable, str(script_path), email, password],
            preexec_fn=os.setsid,
            close_fds=True
        )





def wrap_text_to_width(text, font, max_width):
    metrics = QFontMetrics(font)
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        test_line = current_line + (" " if current_line else "") + word
        if metrics.width(test_line) > max_width:
            lines.append(current_line)
            current_line = word
        else:
            current_line = test_line

    if current_line:
        lines.append(current_line)

    return "\n".join(lines)



def get_browser_paths():
    system = platform.system()
    browsers = {}

    if system == "Linux":
        browsers["chrome"] = which("google-chrome") or which("chrome")
        browsers["firefox"] = which("firefox")
        browsers["edge"] = which("microsoft-edge")  # rare on Linux

    elif system == "Windows":
        chrome_paths = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        ]
        edge_paths = [
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        ]
        firefox_paths = [
            os.path.expandvars(r"%ProgramFiles%\Mozilla Firefox\firefox.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Mozilla Firefox\firefox.exe"),
        ]

        for path in chrome_paths:
            if os.path.exists(path):
                browsers["chrome"] = path
                break
        for path in edge_paths:
            if os.path.exists(path):
                browsers["edge"] = path
                break
        for path in firefox_paths:
            if os.path.exists(path):
                browsers["firefox"] = path
                break

    return browsers

def open_url_in_browser(url, browser_path=None, new_window=False):
    try:
        if browser_path:
            if new_window:
                subprocess.Popen([browser_path, "--new-window", url])
            else:
                subprocess.Popen([browser_path, url])
        else:
            webbrowser.open_new(url)
    except Exception as e:
        print(f"Failed to open URL {url}: {e}")

def load_config(config_path="iris.ini"):
    config = configparser.ConfigParser()
    config.read(config_path)
    return config

def clear_directories(paths):
    for path in paths:
        p = Path(path.strip())
        if p.exists() and p.is_dir():
            print(f"Clearing directory: {p}")
            for child in p.iterdir():
                try:
                    if child.is_file():
                        child.unlink()
                    elif child.is_dir():
                        # Be cautious: this deletes subfolders entirely
                        import shutil
                        shutil.rmtree(child)
                except Exception as e:
                    print(f"Error deleting {child}: {e}")

def unlock_expired_credentials(conn):
    import psycopg2
    with psycopg2.connect(
        host=conn["host"],
        port=conn["port"],
        database=conn["database"],
        user=conn["user"],
        password=conn["password"]
    ) as connection:
        with connection.cursor() as cursor:
            table = conn["credentials_table"]
            cursor.execute(f"""
                UPDATE {table}
                SET assigned_time = NULL
                WHERE assigned_time < NOW()
            """)
            connection.commit()

def get_and_lock_credential(conn, lock_duration_hours=2, student_id=None):
    import psycopg2
    import datetime

    # Enforce minimum lock duration
    lock_duration_hours = max(lock_duration_hours, 2)

    with psycopg2.connect(
        host=conn["host"],
        port=conn["port"],
        database=conn["database"],
        user=conn["user"],
        password=conn["password"]
    ) as connection:
        connection.autocommit = False  # Explicitly manage the transaction
        with connection.cursor() as cursor:
            table = conn["credentials_table"]
            history_table = conn.get("credentials_history_table", "credential_history")

            print("Searching for available credentials...")

            # Only select credentials whose lock has expired or never assigned
            cursor.execute(f"""
                SELECT id, email_address, password
                FROM {table}
                WHERE assigned_time IS NULL OR assigned_time < NOW()
                ORDER BY id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            """)
            result = cursor.fetchone()

            if result is None:
                print("No available credentials found.")
                connection.rollback()
                return None

            id, email, password = result
            print(f"Found credential ID {id} ({email}). Locking it...")

            lock_until = datetime.datetime.utcnow() + datetime.timedelta(hours=lock_duration_hours)

            # Update credential to lock it
            # Corrected SQL block
            cursor.execute(f"""
                UPDATE {table}
                SET assigned_time = %s,
                    status = 'in_use',
                    student_id = %s
                WHERE id = %s
            """, (lock_until, student_id, id))


            # Archive the assignment to credential_history
            cursor.execute("""
                INSERT INTO credential_history (original_credential_id, email_address, student_id)
                VALUES (%s, %s, %s)
            """, (id, email, student_id))

            connection.commit()

            print(f"Credential {id} locked until {lock_until} UTC.")

            return {
                "id": id,
                "email": email,
                "password": password,
            }



# def openEmail (EMAIL,PASS):
#     PROFILE  = EMAIL.split("@")[0].split(".")[0]
#     with sync_playwright() as p:
#         browser = p.firefox.launch(headless=False)
#         context = browser.new_context()
#         page = context.new_page()
# 
#         # Go to Outlook page
#         page.goto("https://www.microsoft.com/en-us/microsoft-365/outlook/email-and-calendar-software-microsoft-outlook")
#         # Click the button that opens the login popup
#         with page.expect_popup() as popup_info:
#             page.locator('#action-oc5b26').click()
#         page1 = popup_info.value  # This is the popup page
# 
#         # Fill in login details
#         page1.get_by_role("textbox", name="Enter your email, phone, or").click()
#         page1.get_by_role("textbox", name="Enter your email, phone, or").fill(EMAIL)
#         page1.get_by_role("button", name="Next").click()
# 
#         page1.get_by_role("textbox", name=("Enter the password for "+PROFILE+".")).click()
#         page1.get_by_role("textbox", name=("Enter the password for "+PROFILE+".")).fill(PASS)
#         page1.get_by_role("textbox", name=("Enter the password for "+PROFILE+".")).press("Enter")
# 
#         # Handle sign-in button
#         try:
#             page1.get_by_role("button", name="Sign in").click()
#         except:
#             pass  # In case 'Enter' already triggered login
# 
#         # Wait for potential redirect
#        # page1.wait_for_url("https://login.microsoftonline.com/common/SAS/ProcessAuth", timeout=10000)
#  
#         # Click "No" on stay signed in dialog
#         try:
#             page1.get_by_role("button", name="No").click()
#         except:
#             pass
#         time.sleep(10)


def main():
    def test():
        #delete contents of documents folder
        # remove quicklinks from file explorer
  
        #Get email Credentials
        window.label.setText ("Getting Email Credentials...")
        window.label.setStyleSheet("color: green;")

        emailcreds = get_and_lock_credential(db_conf, lock_duration_hours= 2, student_id=window.lineEdit.text())
        #emailcreds = get_and_lock_credential(db_conf, lock_duration_hours=1)
        # set up email
        print("------------------------------------------------")
        print("email credentials retrieved")
        print (emailcreds)
        print("------------------------------------------------")
        print("getting Browsers...")
        browsers = get_browser_paths()
        print("Detected browsers:", browsers)
        window.label.setText ("Getting web browsers...")
        Line1 = "Candidate " +  window.lineEdit.text() + " assigned\n" + emailcreds['email']
        window.label.setText(Line1)
        # Open exam in Chrome (or default browser)
        open_url_in_browser(url1, browsers.get("chrome"), new_window=True) ## set up exam window
        # here we populate the email credentials
        # Open URL2 in Firefox or fall back to Chrome/new tab
        #openEmail(emailcreds['email'],emailcreds['password'])  # SET UP EMAIL WINDOW
        # open email browser
        launch_email_browser(emailcreds['email'], emailcreds['password'])


        #window.label.setStyleSheet("color: yellow;")
    # ✅ Create the QApplication first
    app = QtWidgets.QApplication(sys.argv)

    config = load_config()

    # 1. Clear directories
    clear_list = config.get("directories", "clear_paths").split(",")
    clear_directories(clear_list)

    # 2. Read quick links toggle
    clear_quick_links = config.getboolean("file_explorer", "clear_quick_links", fallback=False)
    print(f"Clear quick links: {clear_quick_links}")

    # 3. Read browser paths and URLs
    chrome_path = config.get("browser", "chrome_path")
    edge_path = config.get("browser", "edge_path")
    url1 = config.get("browser", "url1")
    outlook_tab_url = config.get("browser", "outlook_tab_url")
    second_tab = config.get("browser", "second_edge_tab")

    # 4. Read database credentials
    db_conf = {
        "host": config.get("database", "host"),
        "port": config.getint("database", "port"),
        "database": config.get("database", "database"),
        "user": config.get("database", "user"),
        "password": config.get("database", "password"),
        "credentials_table": config.get("database", "credentials_table"),
        "lock_timeout_minutes": config.getint("database", "lock_timeout_minutes")
    }
    


    # ✅ Load UI and connect button
    window = uic.loadUi("iris.ui")
    
     
    pixmap = QPixmap('iris logo.png')
    window.label_3.setPixmap(pixmap)

    
    
    window.pushButton.clicked.connect(test)

    window.show()
    sys.exit(app.exec_())  # ✅ Start the event loop

    

if __name__ == "__main__":
    main()
