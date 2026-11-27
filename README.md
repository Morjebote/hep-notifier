# HEP Outage Notifier

An automated Python scraper that checks the [HEP ODS power outage schedule](https://www.hep.hr/ods/bez-struje/19) for the Šibenik area over the next 4 days and sends Telegram alerts when planned outages match configured locations or streets.

## Features

- **Location & Street Filtering:** Monitors specific towns and filters by street name when specified.
- **Smart State Tracking:** Saves announced outages in `found_outages.json` to prevent duplicate alerts while detecting if HEP changes the scheduled time window for an existing outage.
- **Same-Day Reminders:** Sends a reminder on the morning of a scheduled outage even if it was announced earlier.
- **Layout Change Detection:** Alerts via Telegram if the HEP webpage structure changes unexpectedly.
- **Automated Daily Execution:** Runs every morning at 08:00 AM via GitHub Actions.

## Project Structure

- `.github/workflows/scraper.yml` – GitHub Actions daily schedule & auto-commit workflow
- `main.py` – Core scraping, filtering, and Telegram notification logic
- `found_outages.json` – Persistent record of notified outages
- `app.log` – Log of sent notifications and errors
- `requirements.txt` – Python dependencies
- `.gitignore` – Excludes `.env` and Python cache files

## Setup & Local Usage

1. **Install dependencies:**
   `pip install -r requirements.txt`

2. **Create a `.env` file** in the root directory with your Telegram credentials:
   - `TELEGRAM_BOT_TOKEN=your_bot_token_here`
   - `TELEGRAM_CHAT_ID=your_chat_or_group_id_here`

3. **Run manually:**
   `python main.py`

## Configuration

Edit the settings at the top of `main.py` to adjust monitored locations or forecast range:

- `DAYS_TO_SCRAPE = 4`
- maximum number of days to show in advance (including today) is 4
- `LOCATIONS = [("gaćelezi", False), ("vodice", "zatonska")]`
- Set the second tuple value to `False` to monitor the entire settlement, or provide a lowercase street substring to filter by street.

## GitHub Actions Automation

The workflow in `.github/workflows/scraper.yml` runs daily at `07:00 UTC` (`08:00 CET`):
1. Sets up Python and installs `requirements.txt`.
2. Runs `main.py` using `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` stored in **Repository Secrets**.
3. Automatically commits updates to `found_outages.json` and `app.log` back to the repository.