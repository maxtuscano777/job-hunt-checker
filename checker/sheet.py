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


BOARDS_TAB = "Boards to add"


def _tab(sh, name, header):
    try:
        return sh.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(name, rows=200, cols=len(header))
        ws.append_row(header)
        return ws


def queue_boards(sh, boards):
    """Mac run: hand newly found company boards to the GitHub run."""
    if boards:
        _tab(sh, BOARDS_TAB, ["ATS", "Board slug", "Found by"]).append_rows(
            [[a, s, "Mac (LinkedIn/Google)"] for a, s in sorted(boards)])


def take_queued_boards(sh):
    """GitHub run: read and clear the boards the Mac found."""
    ws = _tab(sh, BOARDS_TAB, ["ATS", "Board slug", "Found by"])
    rows = [r for r in ws.get_all_values()[1:] if len(r) >= 2 and r[0] and r[1]]
    if rows:
        ws.batch_clear([f"A2:C{len(rows) + 1}"])
    return [(r[0], r[1]) for r in rows]
