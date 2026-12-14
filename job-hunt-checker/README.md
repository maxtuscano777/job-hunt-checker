# Job Hunt Checker

Every 2 hours, GitHub Actions looks for new US jobs that match your Keywords tab and adds them to the **Jobs** tab of your Job Hunt Tracker sheet.

## What one run does

1. **Reads your sheet.** The Keywords tab holds the matching rules. The Watchlist tab lists the companies to watch and their tier.
2. **Checks company career pages.** It reads the public job feeds from Greenhouse, Lever, Ashby and Workable for every board in `data/boards.json`. No login and no scraping are involved: these are the feeds companies publish for their own career pages.
3. **Searches broadly.** JobSpy searches Indeed and LinkedIn (logged out) for jobs posted in the last 3 hours.
4. **Grows the board list on its own.** Any job link that points to a Greenhouse, Lever, Ashby or Workable board it hasn't seen is added to the board list. Every Monday it also adds the boards linked from the SimplifyJobs and speedyapply GitHub new-grad lists. The list starts at 35 boards and keeps growing.
5. **Filters each job.** A job is kept only if all of these hold:
   - Its title matches an include group and no exclude term.
   - It's in the US. Onsite or remote both count. A job with several locations is kept if any one is in the US. A plain "Remote" is kept but marked "(check it's US)".
   - Its description doesn't ask for 5+ years of experience.
   - It was posted in the last 72 hours.
6. **Scores and saves.**
   - Each job gets a match score (higher is better):
     - AI app or FDE role: +5. SDE: +3.
     - Early-career title: +3.
     - Watchlist tier A: +2. Tier B: +1.
     - Posted 6 hours ago or less: +2.
     - Remote: +1.
     - Location unclear: −2.
   - New rows go into the Jobs tab, highest score first.
   - If you set up email alerts, you get an email for every job scoring 10 or more.

To change what counts as a match, edit the Keywords tab. No code changes are needed.

## One-time setup (about 15 minutes)

### 1. Create the GitHub repo
1. Create a new **public** repository (public repos get unlimited Actions minutes), for example `job-hunt-checker`.
2. Upload everything in this folder, including the hidden `.github` folder.

### 2. Give the script access to your sheet (Google service account)
1. Go to <https://console.cloud.google.com/> and create a project, for example `job-hunt`.
2. Open **APIs & Services → Library**, search for **Google Sheets API**, and click **Enable**.
3. Open **APIs & Services → Credentials → Create credentials → Service account**. Give it a name, then click **Done**.
4. Open the new service account, go to **Keys → Add key → Create new key → JSON**. A `.json` file downloads. Keep it private and never commit it.
5. Copy the service account's email address (it looks like `…@…iam.gserviceaccount.com`). Open your Job Hunt Tracker sheet, click **Share**, and add that email as an **Editor**.

### 3. Add the repo secrets
In the repo, go to **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret | Value |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | The whole contents of the downloaded `.json` file |
| `SHEET_ID` | `1NYcDb0w2opMpyylDWBH0lwZbbCaEUVA8WwUAt85lbx4` |
| `GMAIL_USER` *(optional)* | Your Gmail address, to get email alerts |
| `GMAIL_APP_PASSWORD` *(optional)* | A Gmail **app password**, not your normal password. Create one at <https://myaccount.google.com/apppasswords> (needs 2-step verification). |

Secrets stay hidden even in a public repo.

### 4. First run
Go to **Actions → Job check → Run workflow** and tick **"Also pull boards from GitHub lists"**. When the run finishes:
- The **Jobs** tab has new rows. Delete the example row.
- `data/boards.json` has grown. Boards that return "not found" 3 times in a row are marked dead and skipped from then on.
- The log ends with a line like `added 23 jobs; skipped {...}` that shows why the other jobs were dropped.

From then on it runs on its own every 2 hours.

## Settings (optional environment variables in the workflow)
- `MAX_AGE_HOURS` (default 72): ignore postings older than this.
- `JOBSPY_HOURS` (default 3): how far back the Indeed and LinkedIn search looks.
- `ALERT_SCORE` (default 10): the lowest score that triggers an email.

## Tests
```
pip install -r requirements.txt pytest
python -m pytest -q tests
```
