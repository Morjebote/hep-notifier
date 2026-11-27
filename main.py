"""This app scraps the site https://www.hep.hr/ods/bez-struje/19 for the upcoming days
on selected locations and checks if there is a power outage in the specified location.
If there is, it sends a telegram message with the date, location, and expected duration
of the outage."""

from datetime import datetime, timedelta
import json
import os
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

#--- Telegram settings ---#
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

#--- Scraper settings ---#
DAYS_TO_SCRAPE = 4
LOCATIONS = [("gaćelezi", False), ("vodice", "zatonska")]

#--- Other settings ---#
JSON_FILE = "found_outages.json"
LOG_FILE = "app.log"
DAYS_HR = [
    "ponedjeljak",
    "utorak",
    "srijedu",
    "četvrtak",
    "petak",
    "subotu",
    "nedjelju",
]

def get_recorded_outages():
    """Reads the recorded outages from JSON file and returns them as a list."""
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def sort_key(item: str):
    """Sorts by Location alphabetically, then Date chronologically"""
    parts = item.split("_")
    location = parts[0]
    date_obj = datetime.strptime(parts[1], "%d.%m.%Y").date()

    return (location, date_obj)

def record_outage(out_id, out_list, mode="rewrite", prefix = ""):
    """Records the new outage to the JSON file"""
    if mode == "modify":
        out_list[:] = [i for i in out_list if not i.startswith(prefix)]

    out_list.append(out_id)
    out_list.sort(key=sort_key)

    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(out_list, f, ensure_ascii=False, indent=2)

def log_message(msg, error=False):
    """Appends a timestamped message to the log file"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        if error:
            f.write(f"{timestamp} [ERROR] {msg}\n")
        else:
            f.write(f"{timestamp} [INFO] {msg}\n")

def send_message(msg):
    """Sends a message to Telegram app via bot API"""
    bot_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    params = {
        "chat_id": CHAT_ID,
        "text": msg,
        "parse_mode": "Markdown",
    }
    try:
        bot_response = requests.post(bot_url, data=params, timeout=100)
        bot_response.raise_for_status()
        log_message(f"Message sent to Telegram: {msg}")
    except requests.RequestException as e:
        log_message(f"Failed to send Telegram message: {e}", error=True)

def strip_ulica(ulica_raw):
    """Strips the ulica text to remove unnecessary parts"""
    if not ulica_raw:
        return ""

    if "potrošači na navedenom području" in ulica_raw.lower():
        return ""

    tokens = ulica_raw.split()
    while tokens and tokens[0].rstrip(":").lower() == "ulica":
        tokens.pop(0)
    stripped = " ".join(tokens).strip()
    if not stripped:
        return ""
    return stripped.title()

recorded_outages = get_recorded_outages()
today_str = datetime.now().strftime("%d.%m.%Y")
broken_layout_notified = False

print(f"Starting scraper at {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}...")
print(f"Loaded {len(recorded_outages)} previously recorded outages.")

for i in range(DAYS_TO_SCRAPE):
    date = (datetime.now() + timedelta(days=i))
    formated_date = date.strftime("%d.%m.%Y")
    url = "https://www.hep.hr/ods/bez-struje/19?dp=sibenik&el=SIB&datum=" + formated_date
    print(f"Scraping data for {formated_date}...")

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"  [!] Error fetching data for {formated_date}: {e}")
        log_message(f"Error fetching data for {formated_date}: {e}", error=True)
        continue

    soup = BeautifulSoup(response.text, "html.parser")

    container = soup.find("div", class_="radwrap")

    if not container:
        print(f"  [!] Layout error: 'radwrap' container not found for {formated_date}.")
        if not broken_layout_notified:
            log_message("Site layout has changed", error=True)
            send_message("Layout stranice je promjenjen." \
                "Provjeri poveznicu https://www.hep.hr/ods/poveznice/bez-struje/19")
            broken_layout_notified = True
        break

    if container.find("div", class_="mjesto"):
        for mjesto in container.find_all("div", class_="mjesto"):
            grad = mjesto.find(class_="grad")
            if not grad:
                print(f"  [!] Layout error: 'grad' element not found for {formated_date}.")
                if not broken_layout_notified:
                    log_message("Site layout has changed", error=True)
                    send_message("Layout stranice je promjenjen." \
                        "Provjeri poveznicu https://www.hep.hr/ods/poveznice/bez-struje/19")
                    broken_layout_notified = True
                break

            for location_grad, location_ulica in LOCATIONS:
                if location_grad in grad.text.lower():
                    ulica_div = mjesto.find(class_="ulica")
                    ulica = ulica_div.text.strip() if ulica_div else ""
                    if location_ulica and location_ulica not in ulica.lower():
                        print(f"  -> Found '{location_grad}' but not for ulica " \
                            f"'{location_ulica}'. Skipping.")
                        continue

                    ulica_stripped = strip_ulica(ulica)
                    ulica_text = ""
                    ulica_id = ""
                    if ulica_stripped:
                        ulica_text = f" (ulica: {ulica_stripped})"
                        ulica_id = "/" + ulica_stripped.lower().replace(" ", "")

                    vrijeme_div = mjesto.find_next_sibling("div", class_="vrijeme")
                    time = vrijeme_div.find(class_="kada").text.strip()
                    id_prefix = f"{location_grad.lower()}{ulica_id}_{formated_date}_"
                    outage_id = id_prefix + time.replace(" ", "")
                    day_of_week = DAYS_HR[date.weekday()]
                    message = None
                    print(f"  -> Found outage for {outage_id}. Checking records...")

                    if formated_date == today_str:
                        message = f"Danas se očekuje nestanak struje u mjestu " \
                            f"*{location_grad.capitalize()}*{ulica_text}. " \
                            f"Očekivano trajanje radova: \n*{time}*"

                    if outage_id not in recorded_outages:
                        if any(outage.startswith(id_prefix) for outage in recorded_outages):
                            print(f"  -> Found existing outage for {id_prefix}. Updating JSON...")
                            record_outage(
                                outage_id,
                                recorded_outages,
                                mode="modify",
                                prefix=id_prefix
                            )

                            message = f"Očekivano vrijeme nestanka struje u mjestu " \
                                f"*{location_grad.capitalize()}*{ulica_text} na dan " \
                                f"{formated_date} ({day_of_week}) je promjenjeno. " \
                                f"Očekivano trajanje radova: \n*{time}*"
                        else:
                            print("  -> Recording new outage in JSON...")
                            record_outage(outage_id, recorded_outages)

                            if formated_date != today_str:
                                message = f"U {day_of_week} ({formated_date}) u mjestu " \
                                    f"*{location_grad.capitalize()}*{ulica_text} neće biti " \
                                    f"struje. Očekivano trajanje radova: \n*{time}*."
                    else:
                        if formated_date != today_str:
                            print("  -> Outage already recorded. Skipping...")

                    if message:
                        print("  -> Sending message to Telegram...")
                        send_message(message)

    else:
        print("  -> No outages found.")

print(f"Scraper finished at {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}.")
