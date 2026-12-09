# A weekly lead follow-up report from three sources

**Illustrative data.** Every company, person, email and number here is made up.

The finished report: [short version](output/report_short.md) and [detailed version](output/report_detailed.md).

## Problem

A sales team keeps deals on a deal board, receives enquiries through website forms and logs contact in a CRM (a customer database). Checking the three against each other by hand every week is slow, and a lead can be missed: it asked, but nobody added it, replied or followed up.

## Data

Made by [make_data.py](make_data.py), the same every time, with problems planted on purpose.

| File | What it holds |
|---|---|
| `enquiries.csv` | 500 website enquiries from two forms, with dates written three ways |
| `deals_last_week.csv`, `deals_this_week.csv` | The deal board last week (166 deals) and this week (175) |
| `crm_contacts.csv` | 169 CRM contacts with owner and last activity |
| `known_names.csv`, `name_decisions.csv` | Company names a person has already confirmed |
| `blocked.csv` | Senders to ignore |
| `memory_last_week.json` | What was already reported, and since when deals have not moved |
| `answer_key.json` | What the report should say for each planted company |

## Method

[lead_report.py](lead_report.py) answers four questions for each of three teams, then lists what a person should check.

| Report section | Rule |
|---|---|
| 1. New leads | Enquiries since the last report, one per company, without blocked senders and our own tests |
| 2. On the deal board? | Match by name, then by confirmed name, then loosely (same first six letters, or one name inside the other). Loose matches are listed to check |
| 3. Follow-up | Gone quiet: no CRM activity for more than a set number of days, on a lead or an open deal. Waiting: no activity since the contact was created |
| 4. Mid-stage deals | Not moved for 7, 14 or 21 days; new; moved; dropped; renamed |
| Check before sending | Loose matches, possible renames, possible spam, dates that look wrong |

**Company names.** "Zenvora Labs Pty Ltd" and "zenvora labs" are treated as one. When a deal disappears and a similar name appears, the report asks whether it was renamed. It never merges two companies on its own, and it remembers the answer.

All limits and day counts are settings at the top of the script. The values here are examples.

**What this demo changes from my working script**

- Teams, data and settings are made up.
- It remembers between weeks in a file, instead of me pasting lists back into the code.
- A date it cannot trust is listed to check, instead of being skipped.
- Words such as "Pty" and "Ltd" are ignored when names are compared.
- The blocked list matches exactly, and the spam score has fewer signals.
- A quiet contact is only linked to a team through that team's own enquiries and deals.

## Checks

| What | How | Result |
|---|---|---|
| Every planted case is reported, and nothing extra | [check_report.py](check_report.py) compares 21 sections for each of 3 teams with the answer key | 114 expected entries, all matched |
| Blocked senders and our own tests stay out | Searched the finished report | Not found |
| Row counts | Counted by the data maker | 500 enquiries, 169 contacts |
| Asking about a rename | Answered the questions, ran again | The answer was saved and not asked again |
| No real names | Compared the made-up names and domains with my work files, on my computer | No matches |

The first run of the checks found one question that was not planted: two unrelated names were 63% alike in spelling, so the report asked whether one had been renamed. Nothing is merged without an answer. The demo records the answer "no".

## Result

| | North | South | Media |
|---|---|---|---|
| New leads | 6 | 6 | 6 |
| Not on the deal board | 3 | 3 | 3 |
| Waiting for our reply | 2 | 2 | 2 |
| Gone quiet | 3 | 3 | 3 |
| Stalled mid-stage deals | 3 | 3 | 3 |

The teams have the same numbers because the same set of problems was planted in each.

## How to run

Needs Python 3 and pandas.

```
pip install pandas
python make_data.py
python lead_report.py
python check_report.py
```

Use `python lead_report.py --ask` to answer the rename questions. It saves your answers in `data/name_decisions.csv`.

## Limits

- Made-up data is cleaner than real data. It proves the rules do what they say, not how often real records break them.
- Loose name matching can be wrong, especially when many company names start with the same word. That is why those matches are listed to check.
- Matching a contact to a company by email domain does not work for free email addresses.
- The script reads files. It does not connect to a live deal board or CRM.

**What I would improve**

1. Score name matches and ask a person about the doubtful ones, instead of accepting "same first six letters".
2. Read the three sources directly, so nobody exports files.
3. Keep a short history, to show whether follow-up is getting faster.

## AI statement

At work, I directed an AI assistant: it wrote the code skeleton from my requirements. I specified the fuzzy matching, repeat and cold-lead rules, checked the results and refined the script after each report run. For this public demo, an AI assistant rewrote the code, made the data and the checks, and drafted this write-up.
