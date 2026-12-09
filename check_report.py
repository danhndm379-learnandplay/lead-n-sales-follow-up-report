"""Checks the report against the answer key: nothing missed and nothing extra.

    python check_report.py
"""

import json
import sys

import lead_report as report

answers = json.loads((report.DATA / "answer_key.json").read_text(encoding="utf-8"))
results, date_problems, memory = report.build()
failures = 0


def check(label, passed, detail=""):
    global failures
    failures += not passed
    print(f"{'PASS' if passed else 'FAIL'}  {label}{'' if passed else '  ' + detail}")


def found(team, section):
    """The company names the report put in one section."""
    r = results[team]
    if section.startswith("stalled"):
        return [d["company"] for d in r["stalled"] if d["step"] == int(section[7:])]
    if section in ("cold", "automatic"):
        return [c["company"] for c in r["cold"] if section == "cold" or c["automatic"]]
    if section in ("new_mid", "dropped", "moved"):
        return [item[0] for item in r[section]]
    if section in ("renamed", "undecided"):
        return [item[1] for item in r[section]]
    if section == "check_matches":
        return sorted({item[0] for item in r[section]})
    if section == "date_problem":
        return [row.company for row in date_problems.itertuples() if row.team == team]
    return [lead.company for lead in r[section]]


sections = sorted({section for team in answers.values() for section in team})
for team in report.TEAMS:
    for section in sections:
        expected = sorted(answers[team].get(section, []))
        actual = sorted(found(team, section))
        check(f"{team}: {section} ({len(expected)})", actual == expected,
              f"expected {expected}, got {actual}")

text = report.report_text(results, date_problems, detailed=True)
blocked = report.read("blocked.csv").value
check("blocked senders appear nowhere in the report", not any(name in text for name in blocked))
check("our own test enquiries appear nowhere", "Website test" not in text)

planted = sum(len(names) for team in answers.values() for names in team.values())
print(f"\n{len(report.TEAMS) * len(sections) + 2} checks, {planted} expected entries, {failures} failures")
sys.exit(1 if failures else 0)
