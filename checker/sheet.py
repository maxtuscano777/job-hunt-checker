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
    """key -> (row number, job link) for every job already in the sheet."""
    rows = sh.worksheet("Jobs").get("D2:I")      # Company .. Job link
    out = {}
    for i, r in enumerate(rows, start=2):
        if len(r) >= 2 and r[0]:
            out.setdefault(keyfn(r[0], r[1]), (i, r[5] if len(r) > 5 else ""))
    return out


def upgrade_links(sh, upgrades):
    """Replace a LinkedIn/Indeed link with the company's own link on an existing row."""
    if upgrades:
        sh.worksheet("Jobs").batch_update(
            [{"range": f"H{row}:I{row}", "values": [[src, url]]} for row, src, url in upgrades])


def remove_duplicates(sh, keyfn):
    """Safety net: if two rows are the same job, keep the first and merge the other's
    location into it. Only deletes a duplicate you haven't touched (Status 'New',
    and no Applied at / Contact / Outreach / Follow-up)."""
    ws = sh.worksheet("Jobs")
    rows = ws.get_all_values()
    first, delete, merges = {}, [], {}
    for i, r in enumerate(rows[1:], start=2):
        r = r + [""] * (16 - len(r))
        if not r[3]:
            continue
        k = keyfn(r[3], r[4])
        if k not in first:
            first[k] = i
            continue
        untouched = r[10] in ("New", "") and not any(r[c].strip() for c in (11, 12, 13, 14))
        if untouched:
            delete.append(i)
            keep = first[k]
            loc = merges.get(keep, rows[keep - 1][6] if len(rows[keep - 1]) > 6 else "")
            if r[6] and r[6] not in loc:
                merges[keep] = (loc + "; " + r[6]).strip("; ")[:120]
    if merges:
        ws.batch_update([{"range": f"G{k}", "values": [[v]]} for k, v in merges.items()])
    for i in sorted(delete, reverse=True):
        ws.delete_rows(i)
    return len(delete)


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
