"""Optional email alert for top matches. Turned on only if GMAIL_USER and GMAIL_APP_PASSWORD
secrets exist (a Gmail app password, not your real password)."""
import os
import smtplib
from email.mime.text import MIMEText


def email_top(jobs, min_score):
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    top = [j for j in jobs if j["score"] >= min_score]
    if not (user and pw and top):
        return
    lines = [f"[{j['score']}] {j['title']} — {j['company']} ({j['location']}, {j['age']}h old)\n{j['url']}\n"
             for j in sorted(top, key=lambda j: -j["score"])]
    msg = MIMEText("\n".join(lines))
    msg["Subject"] = f"{len(top)} new job match{'es' if len(top) > 1 else ''} — apply now"
    msg["From"] = msg["To"] = user
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pw)
        s.send_message(msg)
