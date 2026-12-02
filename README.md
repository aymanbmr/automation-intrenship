# PFE mailer

Sends personalised internship applications (with your CV attached) from your Gmail, slowly and safely.

## Setup (5 minutes, one time)
1. Python 3.9+ is the only requirement (no pip install needed).
2. Google account → turn on **2-Step Verification** → create an **App Password**:
   https://myaccount.google.com/apppasswords
3. `cp .env.example .env` and paste the 16-character app password into it.
4. Put your CV PDF in this folder and set `CV_FILE` in `.env` to its name.
5. Copy `templates/tech.example.txt` → `templates/tech.txt` and `templates/corporate.example.txt` →
   `templates/corporate.txt`, then adjust them to your words.
6. Contact lists (`data/`, `contacts.csv`) and `sent_log.csv` are not in the repository (personal data):
   put your own CSVs in `data/` and run `python clean_contacts.py`.

## Use
```bash
python clean_contacts.py            # already run once: builds contacts.csv
python send_emails.py               # dry run: shows the email + who gets it
python send_emails.py --test        # sends one to yourself: check how it looks
python send_emails.py --send --tier 1 --limit 30
```
Run the last command once a day. `sent_log.csv` remembers who was emailed, so nobody gets two emails.

## Tiers in contacts.csv
- **1** (211): Technopark tech startups + company HR addresses (careers@, recrutement@). Start here.
- **2** (85): other Technopark companies, tech companies' generic contact@ addresses, IBM/Microsoft/HPS Maroc…
- **3** (601): large non-tech companies (cement, food, fuel…). Uses the "digitalisation / DSI" template. Low reply rate.

Removed (see `contacts_rejected.csv`): OCP employees' personal inboxes, Huawei/IBM foreign distributors and
support desks, billing/press/DPO addresses, placeholders, broken addresses, duplicates, schools and incubators.

## Safety rules (to keep your Gmail out of spam / unbanned)
- Max ~30–50 per day, 1–2.5 min apart (the defaults). Gmail's hard limit is 500/day but a new
  cold-sending pattern gets flagged far earlier.
- If Gmail returns an error the script stops; wait until the next day.
- Reply to every answer quickly by hand — that is what turns a cold email into an interview.
