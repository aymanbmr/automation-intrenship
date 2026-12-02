# Automation internship (PFE mailer)

Send personalised internship (PFE) applications, with your CV attached, to ~890 Moroccan companies
from your own Gmail account, slowly and safely. Each email is personalised with the company name.

The contact list is already included and cleaned (`contacts.csv`). You only need your Gmail, your CV
and your own email text.

## What you need
- **Python 3.9 or newer** (https://www.python.org/downloads/). No `pip install` needed.
- A **Gmail account with 2-Step Verification** turned on.
- Your **CV as a PDF**.

## Setup (10 minutes, once)

**1. Download the project**
```bash
git clone https://github.com/aymanbmr/automation-intrenship.git
cd automation-intrenship
```
(or click **Code → Download ZIP** on GitHub and unzip it)

**2. Create a Gmail App Password**
Go to https://myaccount.google.com/apppasswords, create one (any name, e.g. "mailer") and copy
the 16-letter password. This is *not* your normal Gmail password.

**3. Create your `.env` file**
Copy `.env.example` to `.env` and fill it in:
```
GMAIL_ADDRESS=your.name@gmail.com
GMAIL_APP_PASSWORD=abcdefghijklmnop
SENDER_NAME=Your Name
CV_FILE=CV_Your_Name.pdf
```
- Windows (PowerShell): `copy .env.example .env` then `notepad .env`
- macOS / Linux: `cp .env.example .env`

Never share or commit `.env`: it contains your password (it is already in `.gitignore`).

**4. Add your CV**
Put your CV PDF in the project folder, next to `send_emails.py`, with the same name as `CV_FILE`.

**5. Write your email**
Copy the two example templates and rewrite them with **your** school, dates, skills, projects,
name and contacts:
```bash
copy templates\tech.example.txt templates\tech.txt              # PowerShell
copy templates\corporate.example.txt templates\corporate.txt
```
(`cp` instead of `copy` on macOS / Linux)

- `tech.txt` is used for tier 1 and 2 (tech companies), `corporate.txt` for tier 3 (big non-tech companies).
- The first line must stay `Subject: ...`.
- `{company}` is replaced by the company name. Keep it.
- Write your own text: if many students send the same email to the same companies, it ends up in spam.

## Use
```bash
python send_emails.py                    # preview: shows the first email + who would receive it
python send_emails.py --test             # sends ONE email to yourself: check it in Gmail
python send_emails.py --send --tier 1 --limit 25 --min-delay 30 --max-delay 90
```
Run the last command **once a day**. `sent_log.csv` (created on your computer) remembers who you
already emailed, so nobody gets two emails and each run continues where the last one stopped.

Suggested ramp-up: day 1: 25, day 2: 30, day 3: 40, then max 50 per day.
Order: finish `--tier 1`, then `--tier 2`, then `--tier 3`.

Options: `--tier 1,2` (several tiers), `--limit N` (max emails this run),
`--min-delay` / `--max-delay` (seconds between emails).

## Tiers in contacts.csv
- **1** (211): Technopark tech startups + company HR addresses (careers@, recrutement@). Start here.
- **2** (78): other Technopark companies, tech companies' generic addresses (IBM, HPS, Microdata…).
- **3** (601): large non-tech companies (cement, food, fuel…). Uses `corporate.txt`. Low reply rate,
  and many old addresses (menara.ma…) may bounce.

`contacts_rejected.csv` lists what was removed and why (employees' personal inboxes, distributors,
billing/press addresses, duplicates, schools…).

## Your own contact lists (optional)
Replace the CSVs in `data/` (same columns) and run `python clean_contacts.py` to rebuild
`contacts.csv` and `contacts_rejected.csv`.

## Troubleshooting
- **"still the placeholder" / "should be 16 characters"**: paste your App Password in `.env` and save the file.
- **"Gmail rejected the login"**: wrong address or password; create a new App Password.
- **"Could not connect to Gmail"**: check your internet / VPN / antivirus mail shield.
- **"Gmail error … stopping"**: Gmail limited you; stop for today and send fewer tomorrow.

## Safety rules (keep your Gmail out of spam)
- Max ~50 emails per day, with pauses between them (the defaults). Gmail's hard limit is 500/day,
  but a new account sending cold emails gets flagged much earlier.
- If the script stops on a Gmail error, wait until the next day.
- Answer every reply quickly by hand: that is what turns a cold email into an interview.
