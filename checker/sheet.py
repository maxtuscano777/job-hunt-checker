"""Google Sheet access via a service account (GOOGLE_SERVICE_ACCOUNT_JSON + SHEET_ID secrets)."""
import json
import os
import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def open_sheet():
    info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    gc = gspread.authorize(Credentials.from_service_account_info(info, scopes=SCOPES))
    return gc.open_by_key(os.environ["SHEET_ID"])


def read_tab(sh, name):
    return sh.worksheet(name).get_all_values()


def existing_links(sh):
    vals = sh.worksheet("Jobs").col_values(9)  # column I = Job link
    return set(v.strip() for v in vals[1:] if v.strip())


def append_jobs(sh, rows):
    if rows:
        sh.worksheet("Jobs").append_rows(rows, value_input_option="USER_ENTERED")


def existing_keys(sh, keyfn):
    rows = sh.worksheet("Jobs").get("D2:E")      # Company, Title
    return {keyfn(r[0], r[1]) for r in rows if len(r) >= 2}
