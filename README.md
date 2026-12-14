# Job Hunt Checker

Every 2 hours, GitHub Actions looks for new US jobs that match your Keywords tab and adds them to the **Jobs** tab of your Job Hunt Tracker sheet.

## What one run does

1. **Reads your sheet.** The Keywords tab holds the matching rules. The Watchlist tab lists the companies to watch and their tier.
2. **Checks company career pages.** It reads the public job feeds from Greenhouse, Lever, Ashby and Workable for every board in `data/boards.json`. No login and no scraping are involved: these are the feeds companies publish for their own career pages.
3. **Searches broadly.**
   - JobSpy searches Indeed and LinkedIn (logged out) for jobs posted in the last 3 hours, and Google Jobs for jobs posted since yesterday. Google sometimes blocks cloud servers; when it does, that part returns nothing and the run carries on.
   - The current Hacker News "Who is hiring?" thread is read through the free official API. Posts up to 14 days old count, because the thread runs all month. Emails written inside posts are saved as free contacts.
   - **Company apply links:** for each matching LinkedIn job, the checker opens the public job page and takes the company's own apply link. The LinkedIn link moves to Notes. Jobs that are LinkedIn Easy Apply only are marked that way in Notes.
4. **Grows the board list on its own.** Any job link that points to a Greenhouse, Lever, Ashby or Workable board it hasn't seen is added to the board list. Every Monday it also adds the boards linked from the SimplifyJobs and speedyapply GitHub new-grad lists. The list starts at 35 boards and keeps growing.
5. **Filters each job.** A job is kept only if all of these hold:
   - Its title matches an include group and no exclude term.
   - It's in the US. Onsite or remote both count. A job with several locations is kept if any one is in the US. A plain "Remote" is kept but marked "(check it's US)".
   - Its description doesn't ask for 5+ years of experience.
   - It was posted in the last 72 hours.
6. **Scores and saves.**
   - Each job gets a match score (higher is better):
     - AI app role: +6. FDE role: +4. SDE: +3.
     - Early-career title: +3.
     - Watchlist tier A: +2. Tier B: +1.
     - Posted 6 hours ago or less: +2.
     - Remote: +1.
     - Location unclear: −2.
   - New rows go into the Jobs tab, highest score first.
   - If you set up email alerts, you get an email for every job scoring 10 or more.

7. **Finds contacts (optional, needs a free Hunter key).** For each strong new job (score 9 or more) without a contact, it looks up one likely hiring manager (AI or engineering lead, CTO or founder at small companies) and one recruiter through Hunter. They go into the Contacts tab and the job's Contact column, along with the company's email pattern. It checks 1 company per run, to stay inside the free plan's 50 credits a month.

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
| `HUNTER_API_KEY` *(optional, for contacts)* | From hunter.io → sign up free → API → copy your key. |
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
- `CONTACT_MIN_SCORE` (default 9) and `CONTACTS_PER_RUN` (default 1): which jobs get a Hunter lookup, and how many per run.
- `HN_MAX_AGE_DAYS` (default 14): how far back to read Hacker News posts.

## Tests
```
pip install -r requirements.txt pytest
python -m pytest -q tests
```


## LinkedIn and Google from your Mac

LinkedIn and Google block GitHub's servers, so those two sources run on your Mac instead. Both runs write to the same sheet:

- **They check different sources.** The Mac checks LinkedIn and Google. GitHub checks Indeed, company career pages and Hacker News, and does the Hunter contact lookups.
- **They run at different times.** GitHub runs at :17 past odd hours (Eastern). The Mac runs at :47 past even hours, so they never write at the same moment.
- **No duplicates.** Both check the sheet before adding a job.
- **New companies get shared.** When the Mac finds a company's career page through a LinkedIn job, it lists it in a **Boards to add** tab. GitHub moves it into its watch list on the next run.

**One-time setup on your Mac:**
1. Clone your repo: `git clone https://github.com/<you>/job-hunt-checker && cd job-hunt-checker`
2. Run `bash mac/install_mac.sh`. When asked, give the path to the service-account `.json` file you downloaded. It's copied to `~/.jobhunt/`, outside the repo.
3. Test it now: `bash mac/run_local.sh`. Rows from LinkedIn now link to the company's own apply page.

The Mac runs only while it's awake. If it was asleep at run time, it runs once when it wakes. The log is at `~/Library/Logs/jobhunt.log`. To stop the Mac runs: `launchctl unload ~/Library/LaunchAgents/com.jobhunt.checker.plist`.
