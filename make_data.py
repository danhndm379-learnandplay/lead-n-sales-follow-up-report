"""Makes the illustrative (made-up) data, with problems planted on purpose.

It also writes data/answer_key.json: what the report SHOULD say for each planted
company. The key comes from the plan below, not from the report code.

    python make_data.py
"""

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
REPORT_DATE = date(2026, 3, 13)
TEAMS = ["North", "South", "Media"]
OWNERS = ["Alex Rivers", "Sam Okafor", "Jo Lindqvist", "Priya Raman"]
GONE = "Former staff (deactivated)"

random.seed(7)  # the same data every time
used_words = set()

deals_last, deals_this, enquiries, crm = [], [], [], []
known_names, blocked, decisions = [], [], []
reported = {team: [] for team in TEAMS}
stalled_since = {team: {} for team in TEAMS}
answers = {team: {} for team in TEAMS}


def new_word():
    """An invented word, so no real company is named by accident."""
    starts = ["Zen", "Quil", "Vor", "Mel", "Tav", "Brin", "Cal", "Dru", "Fen", "Gal", "Hax", "Ivo",
              "Jun", "Kes", "Lum", "Nov", "Oru", "Pell", "Ras", "Sev", "Tho", "Ulm", "Wex", "Yar"]
    middles = ["va", "mo", "ri", "ta", "lo", "ne", "du", "xi", "pa", "ke"]
    ends = ["ra", "ron", "lex", "dane", "mir", "tis", "vik", "nova", "quin", "zor"]
    while True:
        word = random.choice(starts) + random.choice(middles) + random.choice(ends)
        if word.lower()[:6] not in used_words:
            used_words.add(word.lower()[:6])
            return word


def day(days_ago):
    return REPORT_DATE - timedelta(days=days_ago)


def written(when):
    """The forms write dates in different ways."""
    return random.choice([when.isoformat(), when.strftime("%d/%m/%Y"), when.strftime("%d %b %Y")])


def key_of(name):
    words = name.lower().replace(".", " ").split()
    return "".join(word for word in words if word not in {"pty", "ltd"})


def domain(name):
    return key_of(name) + ".example"


def enquiry(team, company, days_ago, email=None, when=None):
    person = random.choice(["lee", "kim", "noor", "mai", "ben", "ana", "ravi", "yuki"])
    enquiries.append({
        "form": "Media" if team == "Media" else "Events",
        "date": when or written(day(days_ago)),
        "contact": person.title(),
        "email": email or f"{person}@{domain(company)}",
        "company": company,
        "location": team if team != "Media" else "Online",
    })


def contact(company, created_ago, active_ago, owner=None):
    crm.append({
        "email": f"hello@{domain(company)}",
        "owner": owner or random.choice(OWNERS),
        "created": day(created_ago).isoformat(),
        "last_activity": day(active_ago).isoformat(),
    })


def deal(team, company, last=None, this=None):
    for rows, probability in ((deals_last, last), (deals_this, this)):
        if probability is not None:
            rows.append({"team": team, "account_manager": random.choice(OWNERS),
                         "company": company, "probability": probability})


def expect(team, section, company):
    answers[team].setdefault(section, []).append(company)


for team in TEAMS:
    # --- New enquiries this week ---
    c = f"{new_word()} Grid"
    enquiry(team, c, 5); contact(c, 5, 1); deal(team, c, this=10)
    expect(team, "new_leads", c); expect(team, "on_board", c)

    c = f"{new_word()} Cooling"
    enquiry(team, c, 2)
    for section in ("new_leads", "not_on_board", "waiting_reply"):
        expect(team, section, c)

    c = f"{new_word()} Energy"
    enquiry(team, c, 4); contact(c, 4, 1); deal(team, f"{c} Asia Pacific", this=10)
    expect(team, "new_leads", c); expect(team, "on_board", c); expect(team, "check_matches", c)

    c, other = f"{new_word()} Networks", f"{new_word()} Holdings"
    known_names.append({"other_name": other, "standard_name": c})
    enquiry(team, other, 3, email=f"lee@{domain(c)}"); contact(c, 6, 1); deal(team, c, this=10)
    expect(team, "new_leads", c); expect(team, "on_board", c)

    c = f"{new_word()} Labs"
    enquiry(team, c, 5); enquiry(team, f"{c} Pty Ltd", 1); contact(c, 5, 1)
    expect(team, "new_leads", f"{c} Pty Ltd"); expect(team, "not_on_board", f"{c} Pty Ltd")

    c = f"{new_word()} Promotions"
    blocked.append({"value": c})
    enquiry(team, c, 2)  # must not appear anywhere

    c = f"{new_word()[:4]} {random.randint(10000, 99999)}"
    enquiry(team, c, 2, email=f"win{random.randint(100, 999)}@freemail.example")
    for section in ("new_leads", "not_on_board", "waiting_reply", "possible_spam"):
        expect(team, section, c)

    enquiry(team, "Website test", 2, email="tester@ourcompany.example")  # our own test

    c = f"{new_word()} Optics"
    enquiry(team, c, 0, when="2027-04-01"); expect(team, "date_problem", c)
    c = f"{new_word()} Cabling"
    enquiry(team, c, 0, when="next Tuesday"); expect(team, "date_problem", c)

    # --- Companies already reported in an earlier week who ask again ---
    c = f"{new_word()} Fibre"
    reported[team].append(key_of(c))
    enquiry(team, c, 3); expect(team, "again_not_on_board", c)

    c = f"{new_word()} Security"
    reported[team].append(key_of(c))
    enquiry(team, c, 3); contact(c, 30, 2); expect(team, "again_contacted", c)

    c = f"{new_word()} Switchgear"
    reported[team].append(key_of(c))
    enquiry(team, c, 3); deal(team, c, last=10, this=10)  # on the board now: drops off

    # --- Older enquiries since the look-back date ---
    c = f"{new_word()} Pumps"
    enquiry(team, c, 30); expect(team, "older_not_contacted", c)
    c = f"{new_word()} Sensors"
    enquiry(team, c, 40); contact(c, 40, 4); expect(team, "older_contacted", c)
    c = f"{new_word()} Racks"
    enquiry(team, c, 35); deal(team, c, last=10, this=10)  # on the board: not listed

    # --- Deal board ---
    c = f"{new_word()} Systems"
    deal(team, c, last=40, this=40); expect(team, "stalled7", c)
    c = f"{new_word()} Towers"
    deal(team, c, last=25, this=25); stalled_since[team][key_of(c)] = day(15).isoformat()
    expect(team, "stalled14", c)
    c = f"{new_word()} Cloud"
    deal(team, c, last=55, this=55); stalled_since[team][key_of(c)] = day(28).isoformat()
    expect(team, "stalled21", c)
    c = f"{new_word()} Software"
    deal(team, c, last=20, this=50); expect(team, "moved", c)
    c = f"{new_word()} Robotics"
    deal(team, c, this=30); expect(team, "new_mid", c)
    c = f"{new_word()} Logistics"
    deal(team, c, last=40); expect(team, "dropped", c)

    w = new_word()  # really renamed, and someone already confirmed it
    deal(team, f"{w} Data Centres", last=40); deal(team, f"{w} Digital", this=40)
    decisions.append({"old_name": f"{w} Data Centres", "new_name": f"{w} Digital", "same": "yes"})
    expect(team, "renamed", f"{w} Digital")

    w = new_word()  # look alike, but two different companies
    deal(team, f"{w} Power", last=40); deal(team, f"{w} Partners", this=30)
    decisions.append({"old_name": f"{w} Power", "new_name": f"{w} Partners", "same": "no"})
    expect(team, "dropped", f"{w} Power"); expect(team, "new_mid", f"{w} Partners")

    w = new_word()  # nobody has answered yet
    deal(team, f"{w} Metering", last=50); deal(team, f"{w} Metering Services", this=50)
    expect(team, "undecided", f"{w} Metering Services")
    expect(team, "dropped", f"{w} Metering"); expect(team, "new_mid", f"{w} Metering Services")

    # --- CRM follow-up ---
    c = f"{new_word()} Engineering"
    deal(team, c, last=70, this=70); contact(c, 90, 15); expect(team, "cold", c)
    c = f"{new_word()} Controls"
    enquiry(team, c, 100); contact(c, 100, 20); expect(team, "cold", c)
    c = f"{new_word()} Analytics"
    enquiry(team, c, 100); contact(c, 100, 5)   # contacted recently
    c = f"{new_word()} Freight"
    enquiry(team, c, 100); contact(c, 100, 60)  # quiet for too long to chase
    c = f"{new_word()} Interiors"
    enquiry(team, c, 100); contact(c, 100, 15, owner=GONE)  # owner has left
    c = f"{new_word()} Insurance"
    enquiry(team, c, 100); contact(c, 100, 15); deal(team, c, last=100, this=100)  # already won
    c = f"{new_word()} Media House"
    enquiry(team, c, 100); contact(c, 18, 18)
    expect(team, "cold", c); expect(team, "automatic", c)

# --- Background records that should never show up in the report ---
background = [(random.choice(TEAMS), f"{new_word()} {random.choice(['Group', 'Works', 'Supply'])}")
              for _ in range(130)]
for team, company in background:
    probability = random.choice([0, 10, 10, 100])
    deal(team, company, last=probability, this=probability)
    quiet_for = random.choice([0, 1, 3, 6, 45, 90])
    contact(company, 200, quiet_for)
while len(enquiries) < 500:
    team, company = random.choice(background)
    enquiry(team, company, random.randint(80, 250))  # before the look-back date

random.shuffle(enquiries)
random.shuffle(crm)

# A false alarm the first check run found: two unrelated names whose spelling is
# 63% alike. The report only asks, so a person answers "no" once and it is remembered.
decisions.append({"old_name": "Tavduquin Logistics", "new_name": "Lumduquin Robotics", "same": "no"})


def save(file_name, rows):
    with open(DATA / file_name, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


DATA.mkdir(exist_ok=True)
save("deals_last_week.csv", deals_last)
save("deals_this_week.csv", deals_this)
save("enquiries.csv", enquiries)
save("crm_contacts.csv", crm)
save("known_names.csv", known_names)
save("blocked.csv", blocked)
save("name_decisions.csv", decisions)
(DATA / "memory_last_week.json").write_text(
    json.dumps({"reported": reported, "stalled_since": stalled_since}, indent=2), encoding="utf-8")
(DATA / "answer_key.json").write_text(json.dumps(answers, indent=2), encoding="utf-8")

print(f"enquiries {len(enquiries)}, CRM contacts {len(crm)}, "
      f"deals {len(deals_last)} last week and {len(deals_this)} this week")
