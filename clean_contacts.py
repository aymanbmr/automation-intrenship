"""
Step 1 — Merge, clean and rank the contact lists.

Usage:
    python clean_contacts.py

Reads  data/technopark_emails.csv and data/other_emails.csv
Writes contacts.csv           (ready to send, with a priority tier)
       contacts_rejected.csv  (what was removed, and why — check it once)
"""
import csv
import io
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
OUT = Path(__file__).parent

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

PLACEHOLDERS = {"exemple@domaine.com", "nom@exemple.com", "your@email.com"}

# Addresses that go to departments that will never forward a CV.
BAD_LOCAL_PARTS = {
    "facturation", "recouvrement", "transit", "s-client", "invest", "press",
    "dpo", "droits", "content", "support", "apsupport", "aptac", "jtac",
    "tac_support", "solarservice", "webmaster", "crc", "marketing",
    "commexterne", "client", "serviceclientele",
}

# Tech-relevant Technopark sectors -> tier 1. Others -> tier 2.
TECH_SECTORS = {
    "DEVELOPPEMENT INFORMATIQUE", "CYBERSECURITE", "FINTECH", "ED TECH",
    "HEALTH TECH", "HR TECH", "INDUSTRIE 4.0", "ROBOTIQUE", "E-COMMERCE",
    "E-LOGISTIQUE", "AGRI TECH", "PROPTECH", "GAMING", "E-GOV", "FORMATION IT",
    "SSII-INTÉGRATEURS", "GREEN TECH",
}
# Not companies that hire interns (funds, associations, incubators...)
NON_EMPLOYER_SECTORS = {"ACCOMPAGNEMENT"}

# Big-company names that are clearly tech/IT -> tier 2 instead of tier 3
BIG_TECH_HINTS = re.compile(
    r"IBM|MICROSOFT|HIGHTECH PAYMENT|HPS|MICRODATA|DISWAY|SIEMENS|ERICSSON|"
    r"DIMENSION|DDM|CORPORATE SOFTWARE|OMNIDATA|MUNISYS|ECS INFORMATIQUE|CBI|"
    r"CASANET|INTELCIA|TOTAL CALL|MCKINSEY|SAFRAN ENGINEERING|OCP SOLUTIONS|"
    r"WESTCON|BOURSE|SOFT$|3G COM|INTERSIG|ADVANCED VISION",
    re.I,
)

# For morocco_tech rows: only keep the real company domain (the scrape picked up
# distributors / foreign subsidiaries) and prefer HR addresses.
NICE_NAMES = {
    "fgm.ma": "FGM", "hps-worldwide.com": "HPS", "mubawab.ma": "Mubawab",
    "huawei.com": "Huawei", "chronopost.ma": "Chronopost Maroc", "cashplus.ma": "Cash Plus",
    "chari.co": "Chari", "dabadoc.com": "DabaDoc", "edgybrain.com": "EdgyBrain",
    "flexiapps.ma": "FlexiApps", "involys.com": "Involys", "kamioun.com": "Kamioun",
    "marketmedia.ma": "Market Media", "morocode.com": "Morocode", "ora.ma": "ORA Technologies",
    "saham.com": "Saham", "softgroup.ma": "SoftGroup", "systechra.com": "Systechra",
    "wivoagency.com": "Wivo Agency", "yolafresh.com": "YoLa Fresh", "aiox-labs.com": "AIOX Labs",
    "outsourcia.com": "Outsourcia",
}
# Hand-checked removals: same company under another name, or an address that
# belongs to a different company than the one listed.
MANUAL_EXCLUDE = {
    "mail@hps.ma": "same company as HPS (careers@hps-worldwide.com kept)",
    "diamantine@softgroup.ma": "same company as SOFT (soft@softgroup.ma kept)",
    "matel@matelpcmarket.ma": "address belongs to another company (listed as DISWAY)",
    "atento@atento.ma": "address belongs to another company (listed as INTELCIA)",
    "contact@smesi.com": "address belongs to another company (listed as OCP SOLUTIONS)",
    "iamour@afina-sys.co": "address belongs to another company (listed as WESTCON)",
    "msnafweb@microsoft.com": "website inbox, not HR (listed as MICROSOFT MAROC)",
}
# Display-name fixes so the email reads "chez SoftGroup", not "chez Soft".
MANUAL_RENAME = {"soft@softgroup.ma": "SoftGroup", "marociboga@gmail.com": "IBOGA"}

HR_LOCAL = re.compile(r"career|job|recrut|talent|(^|[._-])(rh|hr)([._-]|$)", re.I)


def read_technopark():
    raw = (DATA / "technopark_emails.csv").read_text(encoding="utf-8-sig")
    first_nl = raw.index("\n")
    header = raw[:first_nl]
    header = header[header.index("startup_name"):]  # strip junk prefix
    rows = csv.DictReader(io.StringIO(header + raw[first_nl:]))
    for r in rows:
        sectors = {s.strip().upper() for s in (r["sector"] or "").split(";") if s.strip()}
        if sectors & NON_EMPLOYER_SECTORS and not sectors & TECH_SECTORS:
            tier, why = None, "incubator/association, not an employer"
        elif sectors & TECH_SECTORS:
            tier, why = 1, ""
        else:
            tier, why = 2, ""
        yield {
            "company": r["startup_name"].strip(),
            "email": r["email"],
            "city": (r["technopark_site"] or "").split(";")[0],
            "sector": r["sector"],
            "source": "technopark",
            "tier": tier,
            "reject_reason": why,
        }


def read_other():
    with open(DATA / "other_emails.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            src = r["source"]
            email = r["email"].strip()
            local, _, domain = email.partition("@")
            row = {"company": r["name"].strip().strip('"'), "email": email,
                   "city": "", "sector": "", "source": src,
                   "tier": 3, "reject_reason": ""}

            if src == "ocp_employees":
                # Individual employees' personal work inboxes: mass-mailing
                # them is the fastest way to get reported as spam.
                row["tier"], row["reject_reason"] = None, "individual employee (send manually if you have a reason)"
            elif src == "morocco_tech":
                site = row["company"].lower()            # e.g. hps-worldwide.com
                site_root = site.split(".")[0]
                row["company"] = site
                if site_root not in domain.lower():
                    row["tier"], row["reject_reason"] = None, "not the company's own domain (distributor/other org)"
                elif site in ("ibm.com", "huawei.com") and not HR_LOCAL.search(local):
                    row["tier"], row["reject_reason"] = None, "foreign subsidiary / support inbox"
                elif site in ("emsi.ma", "uir.ac.ma"):
                    row["tier"], row["reject_reason"] = None, "school, not an employer"
                elif site == "taillis.com":
                    row["tier"], row["reject_reason"] = None, "French town hall, not a Moroccan company"
                else:
                    row["tier"] = 1 if HR_LOCAL.search(local) and site != "huawei.com" else 2
                row["company"] = NICE_NAMES.get(site, site)
            else:  # big_companies
                row["tier"] = 2 if BIG_TECH_HINTS.search(row["company"]) else 3
            yield row


def main():
    kept, rejected, seen = [], [], set()
    for row in list(read_technopark()) + list(read_other()):
        email = row["email"].strip().strip('"').lower()
        email = re.sub(r"^u003e", "", email)  # scraping artefact ">contact@..."
        row["email"] = email
        local = email.split("@")[0]
        row["company"] = MANUAL_RENAME.get(email, row["company"])

        reason = row["reject_reason"] or MANUAL_EXCLUDE.get(email, "")
        if not reason:
            if not EMAIL_RE.match(email):
                reason = "invalid address"
            elif email in PLACEHOLDERS:
                reason = "placeholder address"
            elif local in BAD_LOCAL_PARTS:
                reason = "department that won't handle CVs"
            elif email in seen:
                reason = "duplicate"
        if reason:
            row["reject_reason"] = reason
            rejected.append(row)
            continue
        seen.add(email)
        kept.append(row)

    # One email per company: keep the best tier (HR address first).
    best = {}
    for r in sorted(kept, key=lambda r: r["tier"]):
        key = r["company"].lower()
        if key in best:
            r["reject_reason"] = "company already has a better address"
            rejected.append(r)
        else:
            best[key] = r
    kept = sorted(best.values(), key=lambda r: (r["tier"], r["source"], r["company"]))

    fields = ["tier", "company", "email", "city", "sector", "source"]
    with open(OUT / "contacts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(kept)
    with open(OUT / "contacts_rejected.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields + ["reject_reason"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rejected)

    from collections import Counter
    print(f"Kept {len(kept)} contacts:", dict(sorted(Counter(r['tier'] for r in kept).items())))
    print(f"Rejected {len(rejected)}:")
    for reason, n in Counter(r["reject_reason"] for r in rejected).most_common():
        print(f"  {n:4d}  {reason}")


if __name__ == "__main__":
    main()
