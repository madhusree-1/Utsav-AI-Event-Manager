
import os
import gspread
from dotenv import load_dotenv

load_dotenv()

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")


def get_events_sheet():
    if not GOOGLE_SHEET_ID:
        raise ValueError("GOOGLE_SHEET_ID missing in .env")

    gc = gspread.service_account(filename="credentials.json")
    return gc.open_by_key(GOOGLE_SHEET_ID).worksheet("Events")


def save_event(data, status="Pending Approval"):
    sheet = get_events_sheet()

    row = [
        data["event"],
        data["guests"],
        data["overall_budget"],
        data["date"],
        status,
        data["event_id"],
        data.get("email", ""),
        data.get("telegram_chat_id", "")
    ]

    ids = sheet.col_values(6)

    if data["event_id"] in ids:
        n = ids.index(data["event_id"]) + 1
        sheet.update(f"A{n}:H{n}", [row])
    else:
        sheet.append_row(row)


def get_event_by_id(event_id):
    sheet = get_events_sheet()
    records = sheet.get_all_records()

    for record in records:
        if str(record.get("Event ID", "")) == str(event_id):
            return record

    return None


def update_event_status(event_id, status):
    sheet = get_events_sheet()
    ids = sheet.col_values(6)

    if event_id not in ids:
        raise ValueError("Event ID not found")

    row_number = ids.index(event_id) + 1
    sheet.update_cell(row_number, 5, status)

    return True
