"""
Step 2 — Send personalised internship applications through Gmail, slowly.

Setup (once):
  1. Turn on 2-Step Verification on your Google account.
  2. Create an App Password: https://myaccount.google.com/apppasswords
  3. Copy .env.example to .env and fill it in. Put your CV next to this file.

Usage:
  python send_emails.py                      # DRY RUN: shows what would be sent
  python send_emails.py --test               # sends ONE email to yourself
  python send_emails.py --send --tier 1      # real send, tier 1 only
  python send_emails.py --send --limit 30    # real send, max 30 today

Already-sent addresses are logged in sent_log.csv and never emailed twice,
so you can run it every day and it picks up where it stopped.
"""
import argparse
import csv
import mimetypes
import random
import re
import smtplib
import ssl
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

ROOT = Path(__file__).parent
LOG = ROOT / "sent_log.csv"


def load_env():
    env = {}
    path = ROOT / ".env"
    if not path.exists():
        sys.exit("Missing .env — copy .env.example to .env and fill it in.")
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'").strip()
    for key in ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "SENDER_NAME", "CV_FILE"):
        if not env.get(key):
            sys.exit(f".env is missing {key}")
    # Google shows app passwords as "abcd efgh ijkl mnop"; the spaces are not part of it.
    env["GMAIL_APP_PASSWORD"] = re.sub(r"\s", "", env["GMAIL_APP_PASSWORD"])
    return env


def connect(env):
    """Log in to Gmail: port 465 (SSL) first, then 587 (STARTTLS). Exits with a clear message."""
    pw = env["GMAIL_APP_PASSWORD"]
    if set(pw.lower()) == {"x"}:
        sys.exit("GMAIL_APP_PASSWORD in .env is still the placeholder (xxxx...). Paste your App Password.")
    if len(pw) != 16:
        sys.exit(f"GMAIL_APP_PASSWORD should be 16 characters (yours has {len(pw)}). "
                 "Use an App Password, not your normal Gmail password.")
    ctx = ssl.create_default_context()
    last = None
    for port in (465, 587):
        try:
            if port == 465:
                smtp = smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=30)
            else:
                smtp = smtplib.SMTP("smtp.gmail.com", 587, timeout=30)
                smtp.starttls(context=ctx)
            smtp.login(env["GMAIL_ADDRESS"], env["GMAIL_APP_PASSWORD"])
            return smtp
        except smtplib.SMTPAuthenticationError as e:
            sys.exit(f"Gmail rejected the login ({e.smtp_code}). Check GMAIL_ADDRESS and create a NEW "
                     "App Password at https://myaccount.google.com/apppasswords (2-Step Verification must be on).")
        except (smtplib.SMTPException, OSError) as e:
            last = e
            print(f"Port {port} failed: {type(e).__name__}: {e}")
    sys.exit(f"Could not connect to Gmail on 465 or 587 ({type(last).__name__}). Check your internet "
             "connection, VPN, or an antivirus 'mail shield' that scans SMTP.")


def load_template(tier):
    name = "tech.txt" if tier in ("1", "2") else "corporate.txt"
    text = (ROOT / "templates" / name).read_text(encoding="utf-8")
    subject, body = text.split("\n", 1)
    return subject.replace("Subject:", "").strip(), body.lstrip("\n")


def already_sent():
    if not LOG.exists():
        return set()
    with open(LOG, encoding="utf-8") as f:
        # "bounced" addresses are skipped too: retrying them daily hurts your sender reputation.
        return {r["email"].lower() for r in csv.DictReader(f) if r["status"] in ("sent", "bounced")}


def log(row, status, error=""):
    new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "email", "company", "tier", "status", "error"])
        w.writerow([datetime.now().isoformat(timespec="seconds"),
                    row["email"], row["company"], row["tier"], status, error])


def pretty_company(name):
    # "ZEN NETWORKS" -> "Zen Networks"; keep mixed-case names as they are.
    name = re.sub(r"[\s,-]+(SARL\s*AU|SARLAU|SARL|S\.?A\.?R\.?L|SAS|S\.A\.?)\s*$", "", name.strip(), flags=re.I)
    name = re.sub(r"\s+", " ", name)
    if not name.isupper():
        return name
    small = {"and", "de", "du", "des", "la", "le", "les", "et", "the", "of", "pour", "au", "aux", "en"}
    words_not_acronyms = {"ZEN", "STE", "COM", "SUD", "NEW", "TOP", "KEY", "ONE", "BEL", "ALF", "FER", "GAZ", "LAB", "DEV", "BIO"}
    words = []
    for w in name.split(" "):
        if w.lower() in small:
            words.append(w.lower())
        elif (len(w) <= 3 and w not in words_not_acronyms) or any(c.isdigit() for c in w):
            words.append(w)          # acronyms: OCP, HPS, IBM, 3G
        else:
            words.append(w.capitalize())
    return " ".join(words)


def build(env, row):
    subject, body = load_template(row["tier"])
    fields = {"company": pretty_company(row["company"]),
              "location": f'à {row["city"]}' if row.get("city") else "dans vos locaux"}
    msg = EmailMessage()
    msg["From"] = f'{env["SENDER_NAME"]} <{env["GMAIL_ADDRESS"]}>'
    msg["To"] = row["email"]
    msg["Subject"] = subject.format(**fields)
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=env["GMAIL_ADDRESS"].split("@")[1])
    msg.set_content(body.format(**fields))

    cv = ROOT / env["CV_FILE"]
    ctype = mimetypes.guess_type(cv.name)[0] or "application/pdf"
    maintype, subtype = ctype.split("/")
    msg.add_attachment(cv.read_bytes(), maintype=maintype, subtype=subtype, filename=cv.name)
    return msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true", help="really send (default is a dry run)")
    ap.add_argument("--test", action="store_true", help="send one sample to yourself")
    ap.add_argument("--tier", default="1,2", help="tiers to include, e.g. 1 or 1,2,3")
    ap.add_argument("--limit", type=int, default=40, help="max emails this run (keep it low)")
    ap.add_argument("--min-delay", type=int, default=60)
    ap.add_argument("--max-delay", type=int, default=150)
    args = ap.parse_args()

    env = load_env()
    if not (ROOT / env["CV_FILE"]).exists():
        sys.exit(f'CV not found: {env["CV_FILE"]} (put it next to send_emails.py)')

    tiers = {t.strip() for t in args.tier.split(",")}
    sent = already_sent()
    with open(ROOT / "contacts.csv", encoding="utf-8") as f:
        queue = [r for r in csv.DictReader(f)
                 if r["tier"] in tiers and r["email"].lower() not in sent]

    if args.test:
        row = dict(queue[0]) if queue else {"company": "Test SARL", "city": "Casablanca", "tier": "1"}
        row["email"] = env["GMAIL_ADDRESS"]
        queue, args.send, args.limit = [row], True, 1
        print(f"Test mode: sending the '{row['company']}' version to yourself.")

    batch = queue[: args.limit]
    print(f"{len(queue)} contacts left in tier(s) {args.tier}; this run: {len(batch)}")
    if not args.send:
        sample = build(env, batch[0]) if batch else None
        if sample:
            print("\n--- DRY RUN, first email ---")
            print("From:   ", sample["From"])
            print("To:     ", sample["To"])
            print("Subject:", sample["Subject"])
            att = [p.get_filename() for p in sample.iter_attachments()]
            print("Attach: ", ", ".join(att))
            print()
            print(sample.get_body().get_content())
        for r in batch:
            print(f'  would send -> {r["email"]:45s} {r["company"]}')
        print("\nNothing was sent. Add --test to try on yourself, then --send.")
        return

    record = (lambda *a, **k: None) if args.test else log   # test emails never touch sent_log.csv
    smtp = connect(env)
    try:
        for i, row in enumerate(batch, 1):
            msg = build(env, row)
            try:
                try:
                    smtp.send_message(msg)
                except smtplib.SMTPServerDisconnected:
                    # Gmail sometimes drops an idle connection during the long pauses: reconnect once.
                    print("Connection dropped, reconnecting...")
                    smtp = connect(env)
                    smtp.send_message(msg)
                record(row, "sent")
                print(f"[{i}/{len(batch)}] sent -> {row['email']} ({row['company']})")
            except smtplib.SMTPRecipientsRefused as e:
                record(row, "bounced", str(e))
                print(f"[{i}/{len(batch)}] refused -> {row['email']}")
            except (smtplib.SMTPResponseException, smtplib.SMTPServerDisconnected) as e:
                detail = f"{e.smtp_code} {e.smtp_error!r}" if isinstance(e, smtplib.SMTPResponseException) else str(e)
                record(row, "error", detail)
                print(f"Gmail error ({detail}): stopping to protect your account. Try again tomorrow.")
                break
            if i < len(batch):
                time.sleep(random.randint(args.min_delay, args.max_delay))
    finally:
        try:
            smtp.quit()
        except smtplib.SMTPException:
            pass
    print("Done." if args.test else "Done. Log: sent_log.csv")


if __name__ == "__main__":
    main()
