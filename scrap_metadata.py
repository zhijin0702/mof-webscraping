"""
# scrap_metadata.py
- non docker 
- original version but enhanced
- save the actual pdf version 
* will open up the chrome browser
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
import os, time, json, math, shutil, traceback

# ---------- CONFIGURABLE PARAMETERS ----------

url = "https://sprs.parl.gov.sg/search/#/home"
total_number = 620  # Please keep in multiples of 20. This is the total number of entries you would like to scrape
page_start = 0  # Number of pages to skip. ONLY CHANGE ON CODE CRASH. If you want to start from the beginning, set it to 0
search_keyword = ""  # search term (empty = all results)
total_number = total_number - (page_start * 20)

from_date = '15/01/2016'
to_date = '10/11/2025'

f_day = from_date.split('/')[0].lstrip('0') # .lstrip('0') is to remove leading 0
f_month = from_date.split('/')[1].lstrip('0')
f_year = from_date.split('/')[2]

t_day = to_date.split('/')[0].lstrip('0')
t_month = to_date.split('/')[1].lstrip('0')
t_year = to_date.split('/')[2]

# timings
scroll_time = 0.5
load_time = 2


# Function for robust waits
def wait_for_page_ready(driver, timeout=30):
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    # Wait for preloader to vanish if present
    try:
        WebDriverWait(driver, timeout).until(
            EC.invisibility_of_element_located((By.ID, "preloader"))
        )
    except TimeoutException:
        # If the preloader never appears, that's fine, carry on
        pass

# Function for safe clicking
def safe_click_locator(driver, by, value, timeout=15):
    el = WebDriverWait(driver, timeout).until(EC.presence_of_element_located((by, value)))
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        WebDriverWait(driver, timeout).until(EC.element_to_be_clickable((by, value)))
        el.click()
    except Exception:
        driver.execute_script("arguments[0].click();", el)

# Function to extract metadata from the details page
def extract_metadata(driver):
    metadata = {
        "parliament_no": "",
        "session_no": "", 
        "volume_no": "",
        "sitting_no": "",
        "section_name": "",
        "mps_speaking": []
    }
    
    try:
        # Wait for the page to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'container') or contains(@class, 'content')]"))
        )
        
        # Look for tables with metadata 
        tables = driver.find_elements(By.TAG_NAME, "table")
        
        for table in tables:
            try:
                rows = table.find_elements(By.TAG_NAME, "tr")
                for row in rows:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 2:
                        label = cells[0].text.strip()
                        value = cells[1].text.strip()
                        
                        if "Parliament No" in label:
                            metadata["parliament_no"] = value
                        elif "Session No" in label:
                            metadata["session_no"] = value
                        elif "Volume No" in label:
                            metadata["volume_no"] = value
                        elif "Sitting No" in label:
                            metadata["sitting_no"] = value
                        elif "Section Name" in label:
                            metadata["section_name"] = value
                        elif "MPs Speaking" in label or "Speaking" in label:
                            mps_list = [mp.strip() for mp in value.split(',') if mp.strip()]
                            metadata["mps_speaking"] = mps_list
            except Exception as e:
                print(f"Error reading table: {e}")
        
        print(f"Extracted metadata: {metadata}")
        
    except Exception as e:
        print(f"Error in metadata extraction: {e}")
    
    return metadata

# abs path to this script
script_dir = os.getcwd()

# ---------- FOLDER SETUP ----------

# creates 2 directories 
download_directory = os.path.abspath(os.path.join(script_dir, "downloads"))  # temporary raw downloads
output_directory = os.path.abspath(os.path.join(script_dir, "output"))  # organized storage

# Create directories if they don't exist
os.makedirs(download_directory, exist_ok=True)
os.makedirs(output_directory, exist_ok=True)

# Clear download directory safely
try:
    if os.path.exists(download_directory):
        for filename in os.listdir(download_directory):
            file_path = os.path.join(download_directory, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f'Failed to delete {file_path}. Reason: {e}')
except Exception as e:
    print(f"Error clearing download directory: {e}")

# ---------- BROWSER SETUP ----------

def setUp():
    try:
        service = Service(ChromeDriverManager().install())
    except Exception as e:
        print(f"Error with webdriver_manager: {e}")
        print("Falling back to manual ChromeDriver path...")
        chrome_driver_path = os.path.join(script_dir, "chromedriver.exe")
        if not os.path.exists(chrome_driver_path):
            chrome_driver_path = os.path.join(script_dir, "chromedriver-win64", "chromedriver.exe")
        if not os.path.exists(chrome_driver_path):
            raise Exception(f"ChromeDriver not found at {chrome_driver_path}. Please download it from https://chromedriver.chromium.org/")
        service = Service(executable_path=chrome_driver_path)
    
    chrome_options = Options()
    
    appState = {
        "recentDestinations": [
            {
                "id": "Save as PDF",
                "origin": "local",
                "account": ""
            }
        ],
        "selectedDestinationId": "Save as PDF",
        "version": 2 
    }

    prefs = {
        "directory_upgrade": True,
        "download.directory_upgrade": True,
        'printing.print_preview_sticky_settings.appState': json.dumps(appState),
        "download.default_directory": download_directory,
        "savefile.default_directory": download_directory,
        "plugins.always_open_pdf_externally": True,
        "download.prompt_for_download": False,
        "profile.default_content_settings.popups": 0,
    }

    chrome_options.add_experimental_option("prefs", prefs)
    chrome_options.add_argument('--kiosk-printing')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    
    driver = webdriver.Chrome(service=service, options=chrome_options)
    action = ActionChains(driver)

    driver.get(url)
    time.sleep(load_time)

    # Search box
    search_input = driver.find_element(By.XPATH, "//input[@type='text']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", search_input)
    time.sleep(scroll_time)
    search_input.send_keys(search_keyword)

    # Date range
    date_range_label = driver.find_element(By.XPATH, "//label[normalize-space(.)='By Date Range']")
    date_range_parent = date_range_label.find_element(By.XPATH, "./..")
    date_range_select = date_range_parent.find_element(By.TAG_NAME, "select")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", date_range_select)
    time.sleep(scroll_time)
    date_range_select.click()
    time.sleep(scroll_time)
    date_range_option = date_range_select.find_element(By.XPATH, ".//option[normalize-space(.)='Specified range']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", date_range_option)
    time.sleep(scroll_time)
    date_range_option.click()
    time.sleep(load_time)

    # From date
    from_span = driver.find_element(By.XPATH, "//span[normalize-space(.)='From']")
    from_parent = from_span.find_element(By.XPATH, "./../..")
    Select(from_parent.find_element(By.XPATH, ".//select[@title='fromday']")).select_by_visible_text(f_day)
    time.sleep(scroll_time)
    Select(from_parent.find_element(By.XPATH, ".//select[@title='frommonth']")).select_by_visible_text(f_month)
    time.sleep(scroll_time)
    Select(from_parent.find_element(By.XPATH, ".//select[@title='fromyear']")).select_by_visible_text(f_year)
    time.sleep(scroll_time)

    # To date
    to_span = driver.find_element(By.XPATH, "//legend[normalize-space(.)='To']")
    to_parent = to_span.find_element(By.XPATH, "./..")
    Select(to_parent.find_element(By.XPATH, ".//select[@title='today']")).select_by_visible_text(t_day)
    time.sleep(scroll_time)
    Select(to_parent.find_element(By.XPATH, ".//select[@title='tomonth']")).select_by_visible_text(t_month)
    time.sleep(scroll_time)
    Select(to_parent.find_element(By.XPATH, ".//select[@title='toyear']")).select_by_visible_text(t_year)
    time.sleep(scroll_time)

    # Advanced search
    advanced_search = driver.find_element(By.XPATH, "//a[normalize-space(.)='Show Advanced Search']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", advanced_search)
    time.sleep(scroll_time)
    advanced_search.click()

    ministry_of_finance_option = driver.find_element(By.XPATH, "//option[normalize-space(.)='MINISTRY OF FINANCE']")
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", ministry_of_finance_option)
    time.sleep(scroll_time)
    ministry_of_finance_option.click()

    def search(): 
        search_button = driver.find_element(By.XPATH, "//button[@label='Search']")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", search_button)
        time.sleep(scroll_time)
        search_button.click()
        window_handles = driver.window_handles
        driver.switch_to.window(window_handles[-1])

    def skip_pages(page_start):
        count = 0
        if page_start > 0:
            for i in range (0, page_start):
                count += 20
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//h3[normalize-space(.)='Results']"))
                )
                time.sleep(scroll_time)
                next_button = driver.find_element(By.XPATH, "//em[contains(@class, 'fa-angle-right') and contains(@class, 'fa')]")
                next_button = next_button.find_element(By.XPATH, "./..")
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_button)
                time.sleep(load_time)
                next_button.click()
                time.sleep(load_time)
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//h3[normalize-space(.)='Results']"))
        )
        time.sleep(load_time)
        return count
    
    return search, skip_pages, driver

# Function to wait for file existence
def wait_for_file(file_path, timeout=60):
    start_time = time.time()
    while not os.path.exists(file_path):
        if time.time() - start_time > timeout:
            raise FileNotFoundError(f"File {file_path} not found within the timeout period.")
        time.sleep(1)
    time.sleep(load_time)

# Create a json file in output
output_json = os.path.join(output_directory, "output.json")
if not os.path.exists(output_json):
    with open(output_json, 'w') as f:
        json.dump([], f)

def append_to_json(file_path, obj):
    try:
        with open(file_path, 'r+') as file:
            data = json.load(file)
            data.append(obj)
            file.seek(0)
            json.dump(data, file, indent=4)
    except json.JSONDecodeError:
        print("Error: JSON file is empty or has invalid format.")

def count_pdfs_in_output():
    return len([file for file in os.listdir(output_directory) if file.endswith(".pdf")])

def load_existing_indices():
    if os.path.exists(output_json):
        with open(output_json, 'r') as file:
            data = json.load(file)
            return [entry["index"] for entry in data]
    return set()

# ---------- MAIN FUNCTION ----------
def main(total_number, page_start):
    try:
        for run in range(math.ceil(total_number/20)): 
            existing_indices = load_existing_indices()
            print(f"Existing indices: {existing_indices}")

            pdf_count = count_pdfs_in_output()
            page_start = max(page_start, math.floor(pdf_count / 20))
            total_number = max(0, total_number - pdf_count)

            search, skip_pages, driver = setUp()
            search()

            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//h3[text()=' Results ']"))
            )
            time.sleep(load_time)

            count = skip_pages(page_start)

            table = driver.find_element(By.XPATH, "//table")
            tbodys = table.find_elements(By.TAG_NAME, "tbody")

            if not tbodys:
                print("No tbody elements found on this page.")
                break

            for tbody in tbodys:
                count += 1
                if count in existing_indices:
                    print(f"Skipping index {count} as it already exists.")
                    continue
                    
                tds = tbody.find_elements(By.TAG_NAME, "td")
                name = tds[1].text.strip()
                sitting_date = tds[3].text.strip()
                sitting_date = sitting_date.replace("Sitting Date: ", "")
                sitting_date = sitting_date.replace("End Pg :0", "")

                name = "".join([c for c in name if c.isalnum() or c in " -"])
                sitting_date = "".join([c for c in sitting_date if c.isalnum() or c in " -"])
                
                # Click on the result to go to details page
                name_a = tds[1].find_element(By.TAG_NAME, "a")
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", name_a)
                time.sleep(scroll_time)
                name_a.click()

                window_handles = driver.window_handles
                driver.switch_to.window(window_handles[-1])

                # Wait for details page to load and extract metadata HERE
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//a[contains(text(), 'View this Sitting')]"))
                )
                
                print("Extracting metadata from details page...")
                metadata = extract_metadata(driver)

                # Continue with PDF download
                view_report = driver.find_element(By.XPATH, "//a[contains(text(), 'View this Sitting')]")
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", view_report)
                view_report.click()

                window_handles = driver.window_handles
                driver.switch_to.window(window_handles[-1])

                wait_for_page_ready(driver, timeout=30)

                # Ensure the toolbar is present
                WebDriverWait(driver, 30).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "a.printIcon"))
                )

                # Now the overlay should be gone; click safely
                safe_click_locator(driver, By.CSS_SELECTOR, "a.printIcon", timeout=20)

                expected_file_path = os.path.join(download_directory, "download.pdf")
                wait_for_file(expected_file_path)

                custom_filename = f"{name}_{sitting_date}.pdf"
                if len(name) > 180:
                    short_name = " ".join(name[:180].split(" ")[:-1])
                    custom_filename = f"{short_name}_{sitting_date}.pdf"
                    
                downloaded_files = os.listdir(download_directory)

                # Meta data
                doc_meta = {
                    "file_name": custom_filename,
                    "full_name": name,
                    "sitting_date": sitting_date.split("Vol")[0].strip(),
                    "vol": sitting_date.split("Vol")[1].strip() if "Vol" in sitting_date else "",
                    "parliament_no": metadata["parliament_no"],
                    "session_no": metadata["session_no"],
                    "sitting_no": metadata["sitting_no"],
                    "section_name": metadata["section_name"],
                    "mps_speaking": metadata["mps_speaking"],
                    "index": count  
                }

                for file in downloaded_files:
                    if file.endswith(".pdf"):
                        old_file_path = os.path.join(download_directory, file)
                        custom_filename = custom_filename.replace("//", "/").replace("\\\\", "\\")
                        new_file_path = os.path.join(output_directory, custom_filename)
                        
                        if len(new_file_path) > 240:
                            print(f"File path too long: {new_file_path}")
                            new_file_path = new_file_path[:240] + ".pdf"
                            doc_meta["file_name"] = new_file_path.split("\\")[-1]
                        
                        if os.path.exists(new_file_path):
                            print(f"File already exists: {new_file_path}")
                            new_file_path = new_file_path.replace(".pdf", f"_{count}.pdf")
                            doc_meta["file_name"] = new_file_path.split("\\")[-1]
                        
                        shutil.move(old_file_path, new_file_path)
                        print(f"File renamed to: {new_file_path}\n")
                        
                        if count not in existing_indices:
                            append_to_json(output_json, doc_meta)
                        break

                time.sleep(load_time)

                # Close tabs and return to results
                driver.close()
                window_handles = driver.window_handles
                driver.switch_to.window(window_handles[-1])
                time.sleep(scroll_time)
                driver.close()
                window_handles = driver.window_handles
                driver.switch_to.window(window_handles[-1])

            time.sleep(scroll_time)
            driver.close()
            window_handles = driver.window_handles
            driver.switch_to.window(window_handles[-1])
            
            page_start += 1
            driver.quit()
        print("Done")

    except Exception as e:
        print(f"[WARN] Run aborted on page {page_start}: {e}")
        traceback.print_exc()
        try:
            driver.quit()
        except:
            pass
        return
    
MAX_RETRIES = 3
for attempt in range(MAX_RETRIES):
    try:
        print(f"\n=== Run Attempt {attempt+1}/{MAX_RETRIES} ===")
        main(total_number, page_start)
        print("✅ Script completed successfully.")
        break  # Exit the retry loop if success
    except Exception as e:
        print(f"[Attempt {attempt+1}/{MAX_RETRIES}] Failed: {e}")
        if attempt < MAX_RETRIES - 1:
            print("Retrying in 5 seconds...\n")
            time.sleep(5)
        else:
            print("❌ Reached maximum retries, stopping.\n")
