"""Weekly lead follow-up report. Demo on illustrative (made-up) data.

It reads three sources (the deal board, the website enquiry forms and the CRM),
applies the follow-up rules, and writes a short and a detailed report per team.

    python lead_report.py          unsure name matches are listed for you to check
    python lead_report.py --ask    asks you y or n about each possible rename
"""

import json
import re
import sys
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
DATA = HERE / "data"
OUTPUT = HERE / "output"

# ---------- Settings (example values: change them to suit the team) ----------
LAST_REPORT = date(2026, 3, 6)
REPORT_DATE = date(2026, 3, 13)
LOOK_BACK_FROM = date(2026, 1, 5)   # leads that never reached the board are followed from here
TEAMS = ["North", "South", "Media"]
MID_STAGE = (20, 60)                # deal probability in percent
ACTIVE_UP_TO = 90                   # above this a deal is as good as closed
STALL_STEPS = (21, 14, 7)           # days with no change, largest first
COLD_AFTER_DAYS = 10                # no activity for longer than this is "gone quiet"
COLD_UNTIL_DAYS = 30                # older than this is no longer chased
REPLY_GAP_DAYS = 2                  # activity this close to creation was logged automatically
SIMILAR_ENOUGH = 0.6                # 0 to 1, how alike two spellings are
SPAM_SCORE_LIMIT = 3
OWN_DOMAIN = "ourcompany.example"
FREE_MAIL = {"freemail.example"}
LEGAL_WORDS = {"pty", "ltd", "limited", "inc", "llc", "co", "company", "tnhh"}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d %b %Y")


# ---------- Small helpers ----------
def read(file_name):
    table = pd.read_csv(DATA / file_name, dtype=str).fillna("")
    return table.apply(lambda column: column.str.strip())


def clean_name(name):
    """'Zenvora Labs Pty Ltd' and 'zenvora labs' both become 'zenvoralabs'."""
    words = re.findall(r"\w+", str(name).lower())
    return "".join(word for word in words if word not in LEGAL_WORDS)


def parse_date(text):
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(str(text).strip(), date_format).date()
        except ValueError:
            pass
    return None


def short_date(day):
    return f"{day.day} {day:%b}"


def domain_of(email):
    return email.split("@")[1].lower() if "@" in email else ""


def standard_name(name, known_names):
    """The agreed name for a company, if someone has confirmed one before."""
    return known_names.get(clean_name(name), name)


def in_mid_stage(probability):
    return MID_STAGE[0] <= probability <= MID_STAGE[1]


# ---------- Name matching ----------
def part_of(first, second):
    """True when two cleaned names start the same, or one sits inside the other."""
    shorter, longer = sorted([first, second], key=len)
    same_start = len(shorter) >= 6 and first[:6] == second[:6]
    inside = len(shorter) >= 4 and shorter in longer
    return same_start or inside


def might_be_same(first, second):
    first, second = clean_name(first), clean_name(second)
    alike = SequenceMatcher(None, first, second).ratio() >= SIMILAR_ENOUGH
    return alike or part_of(first, second)


def find_on_board(company, board_names, known_names):
    """Is this company already on the deal board? Returns (board name, how sure)."""
    for name in board_names:
        if clean_name(name) == clean_name(company):
            return name, "exact"
    agreed = clean_name(standard_name(company, known_names))
    for name in board_names:
        if clean_name(standard_name(name, known_names)) == agreed:
            return name, "known"
    for name in board_names:
        if part_of(clean_name(company), clean_name(name)):
            return name, "loose"  # counted, but a person should check it
    return None, None


# ---------- Deal board: this week against last week ----------
def deals_for(table, team):
    deals = table[table.team == team]
    return {clean_name(row.company): (row.company, int(row.probability)) for row in deals.itertuples()}


def compare_deals(last, this, decisions, ask):
    appeared = [key for key in this if key not in last]
    dropped = [key for key in last if key not in this]
    renamed, undecided = [], []

    for old in list(dropped):
        for new in list(appeared):
            old_name, new_name = last[old][0], this[new][0]
            if not might_be_same(old_name, new_name):
                continue
            answer = decisions.get((old, new))
            if answer is None and ask:
                typed = input(f"Is '{old_name}' now called '{new_name}'? (y/n) ")
                answer = typed.strip().lower() == "y"
                decisions[(old, new)] = answer
                with open(DATA / "name_decisions.csv", "a", encoding="utf-8") as file:
                    file.write(f"{old_name},{new_name},{'yes' if answer else 'no'}\n")
            if answer is None:
                undecided.append((old_name, new_name))
            elif answer:
                renamed.append((old_name, new_name))
                dropped.remove(old)
                appeared.remove(new)
                break

    moved = [
        (this[key][0], last[key][1], this[key][1])
        for key in this
        if key in last and this[key][1] != last[key][1]
        and (in_mid_stage(this[key][1]) or in_mid_stage(last[key][1]))
    ]
    return {
        "new_mid": [this[key] for key in appeared if in_mid_stage(this[key][1])],
        "moved": moved,
        "dropped": [last[key] for key in dropped if in_mid_stage(last[key][1])],
        "renamed": renamed,
        "undecided": undecided,
    }


def stalled_deals(last, this, stalled_since):
    """Mid-stage deals whose probability has not moved. Remembers when that began."""
    stalled, remember = [], {}
    for key, (name, probability) in this.items():
        if key not in last or last[key][1] != probability or not in_mid_stage(probability):
            continue
        since = parse_date(stalled_since.get(key, "")) or LAST_REPORT
        remember[key] = since.isoformat()
        days = (REPORT_DATE - since).days
        step = next((step for step in STALL_STEPS if days >= step), None)
        if step:
            stalled.append({"company": name, "probability": probability, "days": days, "step": step})
    return stalled, remember


# ---------- Enquiries and spam ----------
def load_enquiries():
    """Returns the usable enquiries, and the ones whose date cannot be trusted."""
    table = read("enquiries.csv")
    table["day"] = table.date.map(parse_date)
    table["domain"] = table.email.str.lower().map(domain_of)
    table["team"] = [row.location if row.form == "Events" else "Media" for row in table.itertuples()]
    table = table[table.domain != OWN_DOMAIN]  # our own test enquiries
    bad_date = table.day.map(lambda day: day is None or pd.isna(day) or day > REPORT_DATE)
    return table[~bad_date], table[bad_date]


def is_blocked(lead, blocked):
    return (
        clean_name(lead.company) in {clean_name(value) for value in blocked}
        or lead.email.lower() in blocked
        or lead.domain in blocked
    )


def spam_score(lead):
    score = 0
    if "@" not in lead.email:
        score += 3
    if lead.domain in FREE_MAIL:
        score += 1
    if re.search(r"\d{3,}", clean_name(lead.company)):  # a name full of numbers
        score += 2
    if not lead.location:
        score += 1
    return score


def one_per_company(leads, known_names, blocked):
    """Newest enquiry per company, without blocked senders. Repeats do not count twice."""
    if leads.empty:
        return []
    leads = leads.assign(company=[standard_name(name, known_names) for name in leads.company])
    leads = leads.assign(key=leads.company.map(clean_name))
    leads = leads.sort_values("day").drop_duplicates("key", keep="last")
    return [lead for lead in leads.itertuples() if not is_blocked(lead, blocked)]


# ---------- CRM ----------
def load_crm():
    table = read("crm_contacts.csv")
    table["domain"] = table.email.str.lower().map(domain_of)
    table["created_day"] = table.created.map(parse_date)
    table["active_day"] = table.last_activity.map(parse_date)
    return table[~table.owner.str.contains("deactivated", case=False)]


def was_contacted(domain, crm):
    """Someone did something after the contact was first created."""
    return any(
        (row.active_day - row.created_day).days > REPLY_GAP_DAYS
        for row in crm[crm.domain == domain].itertuples()
    )


def domain_belongs_to(domain, company):
    label, name = domain.split(".")[0], clean_name(company)
    return len(name) >= 4 and (name in label or label in name or name[:6] in label)


def quiet_contacts(crm, team_enquiries, deals, closed_companies):
    active = [name for name, probability in deals.values() if MID_STAGE[0] <= probability <= ACTIVE_UP_TO]
    enquirers = {row.domain: row.company for row in team_enquiries.itertuples()}
    quiet, seen = [], set()

    for row in crm.sort_values("active_day", ascending=False).itertuples():
        if row.domain in seen or row.domain == OWN_DOMAIN:
            continue
        seen.add(row.domain)  # only the newest activity per company counts
        days = (REPORT_DATE - row.active_day).days
        if not COLD_AFTER_DAYS < days <= COLD_UNTIL_DAYS:
            continue
        if any(domain_belongs_to(row.domain, name) for name in closed_companies):
            continue  # already won or lost
        deal = next((name for name in active if domain_belongs_to(row.domain, name)), None)
        if row.domain not in enquirers and not deal:
            continue  # nothing links this contact to this team
        automatic = (row.active_day - row.created_day).days <= REPLY_GAP_DAYS
        quiet.append({
            "company": enquirers.get(row.domain) or deal,
            "days": days,
            "owner": row.owner,
            "automatic": automatic,
        })
    return sorted(quiet, key=lambda item: -item["days"])


# ---------- Put one team together ----------
def team_report(team, source, memory, decisions, ask):
    this = deals_for(source["deals_this"], team)
    last = deals_for(source["deals_last"], team)
    known, blocked, crm = source["known"], source["blocked"], source["crm"]
    enquiries = source["enquiries"][source["enquiries"].team == team]
    reported = set(memory["reported"].get(team, []))
    board = [name for name, _ in this.values()]

    result = compare_deals(last, this, decisions, ask)
    result["stalled"], stalled_memory = stalled_deals(last, this, memory["stalled_since"].get(team, {}))

    this_week = one_per_company(enquiries[enquiries.day >= LAST_REPORT], known, blocked)
    older = one_per_company(
        enquiries[(enquiries.day >= LOOK_BACK_FROM) & (enquiries.day < LAST_REPORT)
                  & ~enquiries.email.isin([lead.email for lead in this_week])],
        known, blocked,
    )
    new = [lead for lead in this_week if lead.key not in reported]
    again = [lead for lead in this_week if lead.key in reported]

    result.update({key: [] for key in (
        "on_board", "not_on_board", "again_not_on_board", "again_contacted",
        "older_not_contacted", "older_contacted", "check_matches")})

    def look_up(lead):
        name, how = find_on_board(lead.company, board, known)
        if how == "loose":
            result["check_matches"].append((lead.company, name))
        return name

    graduated = set()
    for lead in new:
        result["on_board" if look_up(lead) else "not_on_board"].append(lead)
    for lead in again:
        if look_up(lead):
            graduated.add(lead.key)  # on the board now, so stop following it
        else:
            result["again_contacted" if was_contacted(lead.domain, crm) else "again_not_on_board"].append(lead)
    for lead in older:
        if not look_up(lead):
            result["older_contacted" if was_contacted(lead.domain, crm) else "older_not_contacted"].append(lead)

    result["new_leads"] = sorted(new, key=lambda lead: lead.day, reverse=True)
    result["waiting_reply"] = [lead for lead in new if not was_contacted(lead.domain, crm)]
    result["possible_spam"] = [lead for lead in new + older if spam_score(lead) >= SPAM_SCORE_LIMIT]
    result["cold"] = quiet_contacts(crm, enquiries, this, source["closed"])

    remember = {
        "reported": sorted((reported | {lead.key for lead in new}) - graduated),
        "stalled_since": stalled_memory,
    }
    return result, remember


# ---------- Write the report ----------
def names(items):
    return ", ".join(items) if items else "None"


def report_text(results, date_problems, detailed):
    def lead_names(leads):
        spam = {lead.key for team in results.values() for lead in team["possible_spam"]}
        labels = []
        for lead in leads:
            label = lead.company + (" (possible spam)" if lead.key in spam else "")
            if detailed:
                label += f" [{short_date(lead.day)}, {lead.email}]"
            labels.append(label)
        return names(labels)

    title = "Detailed" if detailed else "Short"
    lines = [
        f"# {title} lead report, {short_date(REPORT_DATE)} {REPORT_DATE.year}",
        "",
        f"**Illustrative data.** Covers {short_date(LAST_REPORT)} to {short_date(REPORT_DATE)}.",
    ]
    for team, r in results.items():
        quiet = [
            c["company"] + (f" [{c['days']} days, {c['owner']}]" if detailed else "")
            + (" (activity was automatic)" if c["automatic"] else "")
            for c in r["cold"]
        ]
        lines += [
            "", f"## {team}",
            "", f"### 1. New leads since {short_date(LAST_REPORT)}: {len(r['new_leads'])}",
            "", lead_names(r["new_leads"]),
            "", "### 2. Is each lead on the deal board?",
            "",
            f"- Yes: {lead_names(r['on_board'])}",
            f"- No: {lead_names(r['not_on_board'])}",
            f"- Asked again, still not on the board: {lead_names(r['again_not_on_board'])}",
            f"- Asked again, contacted but not on the board: {lead_names(r['again_contacted'])}",
            f"- Older, not on the board, no contact: {lead_names(r['older_not_contacted'])}",
            f"- Older, contacted but not on the board: {lead_names(r['older_contacted'])}",
            "", "### 3. Follow-up",
            "",
            f"- Gone quiet (over {COLD_AFTER_DAYS} days): {names(quiet)}",
            f"- Waiting for our reply: {names([lead.company for lead in r['waiting_reply']])}",
            "", f"### 4. Deals at {MID_STAGE[0]} to {MID_STAGE[1]}%",
            "",
        ]
        for step in sorted(STALL_STEPS):
            stuck = [
                d["company"] + (f" [{d['probability']}%, {d['days']} days]" if detailed else "")
                for d in r["stalled"] if d["step"] == step
            ]
            lines.append(f"- No change for {step} days or more: {names(stuck)}")
        lines += [
            f"- New: {names([f'{name} ({p}%)' for name, p in r['new_mid']])}",
            f"- Moved: {names([f'{name} ({old}% to {new}%)' for name, old, new in r['moved']])}",
            f"- Dropped off: {names([f'{name} (was {p}%)' for name, p in r['dropped']])}",
            f"- Renamed: {names([f'{old} is now {new}' for old, new in r['renamed']])}",
        ]
        checks = [f"Is '{lead}' the same as '{deal}' on the board?" for lead, deal in r["check_matches"]]
        checks += [f"Was '{old}' renamed to '{new}'? Run with --ask to answer." for old, new in r["undecided"]]
        checks += [f"Possible spam: {lead.company}" for lead in r["possible_spam"]]
        checks += [f"Date looks wrong: {row.company} ('{row.date}')"
                   for row in date_problems.itertuples() if row.team == team]
        lines += ["", "### Check before sending", ""] + [f"- {check}" for check in checks or ["Nothing"]]
    return "\n".join(lines) + "\n"


# ---------- Run ----------
def build(ask=False):
    enquiries, date_problems = load_enquiries()
    deals_last, deals_this = read("deals_last_week.csv"), read("deals_this_week.csv")
    all_deals = pd.concat([deals_last, deals_this])
    source = {
        "deals_last": deals_last,
        "deals_this": deals_this,
        "enquiries": enquiries,
        "crm": load_crm(),
        "known": {clean_name(row.other_name): row.standard_name for row in read("known_names.csv").itertuples()},
        "blocked": {value.lower() for value in read("blocked.csv").value},
        "closed": sorted(set(all_deals[all_deals.probability.isin(["0", "100"])].company)),
    }
    decisions = {
        (clean_name(row.old_name), clean_name(row.new_name)): row.same == "yes"
        for row in read("name_decisions.csv").itertuples()
    }
    memory = json.loads((DATA / "memory_last_week.json").read_text(encoding="utf-8"))

    results, next_memory = {}, {"reported": {}, "stalled_since": {}}
    for team in TEAMS:
        results[team], remember = team_report(team, source, memory, decisions, ask)
        next_memory["reported"][team] = remember["reported"]
        next_memory["stalled_since"][team] = remember["stalled_since"]
    return results, date_problems, next_memory


def main():
    results, date_problems, next_memory = build(ask="--ask" in sys.argv)
    OUTPUT.mkdir(exist_ok=True)
    for file_name, detailed in (("report_short.md", False), ("report_detailed.md", True)):
        (OUTPUT / file_name).write_text(report_text(results, date_problems, detailed), encoding="utf-8")
    (OUTPUT / "memory_next_week.json").write_text(json.dumps(next_memory, indent=2), encoding="utf-8")

    summary = pd.DataFrame({
        team: {
            "New leads": len(r["new_leads"]),
            "Not on the board": len(r["not_on_board"]),
            "Waiting for reply": len(r["waiting_reply"]),
            "Gone quiet": len(r["cold"]),
            "Stalled deals": len(r["stalled"]),
        }
        for team, r in results.items()
    })
    print(summary.to_string())
    print(f"\nReports written to {OUTPUT.name}/")


if __name__ == "__main__":
    main()
