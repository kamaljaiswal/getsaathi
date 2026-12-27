"""The template of the weekly report. It runs at Sarvam, in the agent's sandbox: figures, brand and words in, one PDF out.

The layout is fixed, so every week looks alike. All tables and charts are drawn from the figures; only the words are the agent's.
"""
import json
import re
import sys
from html import escape

LETTERS = "two three four five six seven eight nine ten eleven twelve".split()
GREY, INK = "#a8a29e", "#1c1917"
CSS = """@page { size: A4; margin: 15mm 16mm 16mm; @bottom-left { content: element(foot) } @bottom-right { content: counter(page) " / " counter(pages); font: 7.5pt "Noto Sans"; color: #57534e } }
* { box-sizing: border-box } body { margin: 0; color: #1c1917; font: 9pt/1.42 "Noto Sans", "Lohit Devanagari", "Lohit Kannada", "Lohit Bengali", "Lohit Tamil", "Lohit Telugu", "DejaVu Sans", sans-serif }
.foot { position: running(foot); font-size: 7.5pt; color: #57534e }
header { display: flex; align-items: center; gap: 10pt; padding-bottom: 9pt; border-bottom: 2.5pt solid COLOUR } header img { max-height: 34pt; max-width: 110pt }
header b { font-size: 13pt; flex: 1 } header div { text-align: right } header strong { display: block; font-size: 13pt; color: COLOUR }
h1 { font-size: 15pt; line-height: 1.28; margin: 13pt 0 5pt } h2 { font-size: 10.5pt; margin: 13pt 0 3pt } p { margin: 0 }
.four { display: flex; margin-top: 11pt; border: .6pt solid #d6d3d1; border-radius: 5pt } .four div { flex: 1; padding: 7pt 10pt } .four div + div { border-left: .6pt solid #d6d3d1 }
.four b { display: block; font-size: 17pt; line-height: 1.2 } .four small, .more { font-size: 7.5pt; color: #57534e }
ol { margin: 0; padding-left: 14pt } li { margin-bottom: 3pt } table { width: 100%; border-collapse: collapse } tr, .chart { break-inside: avoid } h2 { break-after: avoid }
th { text-align: left; font-size: 7.5pt; color: #57534e; border-bottom: .8pt solid #1c1917; padding: 2pt 6pt 2pt 0 } td { padding: 3.2pt 6pt 3.2pt 0; border-bottom: .4pt solid #e7e5e4; overflow-wrap: anywhere; vertical-align: top }
.n { text-align: right; padding-right: 0; white-space: nowrap } .two { display: flex; gap: 18pt } .two > div { flex: 1; min-width: 0 }"""


def money(n) -> str:
    """Rs 1,14,800: thousands, then pairs."""
    if n is None:
        return "Not noted"
    head, tail = str(n)[:-3], str(n)[-3:]
    pairs = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return f"Rs {pairs},{tail}" if head else f"Rs {tail}"


def table(rows: list[dict], columns: list[tuple], more: int = 0) -> str:
    cell = lambda r, get: escape(str(get(r) if callable(get) else r[get]))  # noqa: E731
    head = "".join(f'<th class="{"n" if right else ""}">{name}</th>' for name, _, right in columns)
    body = "".join("<tr>" + "".join(f'<td class="{"n" if right else ""}">{cell(r, get)}</td>' for _, get, right in columns) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>" + (f'<p class="more">{more} more not listed here.</p>' if more else "")


def chart(title: str, weeks: list[dict], key: str, colour: str, say=str) -> str:
    """Eight bars, each with its value. The last one is this week."""
    most, bars = max([w[key] for w in weeks] + [1]), []
    for i, w in enumerate(weeks):
        high, x = 62 * w[key] / most, 4 + i * 30
        bars.append(f'<rect x="{x}" y="{80 - high:.1f}" width="22" height="{max(high, .8):.1f}" fill="{colour if i == len(weeks) - 1 else GREY}"/>'
                    f'<text x="{x + 11}" y="{76 - high:.1f}">{escape(say(w[key]))}</text><text x="{x + 11}" y="90">{escape(w["from"])}</text>')
    return (f'<div class="chart"><h2>{title}</h2><svg viewBox="0 0 244 95" width="100%"><g font-family="Noto Sans" font-size="6.6" text-anchor="middle" fill="{INK}">'
            f'{"".join(bars)}</g><line x1="0" x2="244" y1="80" y2="80" stroke="#78716c" stroke-width=".6"/></svg></div>')


def html(f: dict, brand: dict, words: dict) -> str:
    colour, now, before = brand["colour"], f["this_week"], f["week_before"]
    asset = ("Asset", lambda r: f"{r['asset']} ({r['tag']})", False)
    four = [("Reported", now["reported"], f"Week before: {before['reported']}"), ("Fixed", now["fixed"], f"Week before: {before['fixed']}"),
            ("Still open", now["still_open"], "As of today"), ("Spent on repairs", money(now["spent"]), f"Week before: {money(before['spent'])}")]
    needs = "".join(f"<li><b>{escape(n['what'])}</b>. {escape(n['why'])}</li>" for n in words["needs"])
    out = [f'<div class="foot">{escape(brand["line"])}{" · " if brand["line"] else ""}{"Made-up data. " if f["made_up_data"] else ""}Figures counted by Asset Saathi. The words at the top are written by AI.</div>',
           f'<header>{f"""<img src="{escape(brand["logo"])}" alt="">""" if brand["logo"] else ""}<b>{escape(brand["name"])}</b><div><strong>Weekly report</strong>{escape(f["week"])}</div></header>',
           f"<h1>{escape(words['headline'])}</h1><p>{escape(words['summary'])}</p>",
           '<div class="four">' + "".join(f"<div>{name}<b>{value}</b><small>{small}</small></div>" for name, value, small in four) + "</div>",
           f"<h2>What needs you</h2>{f'<ol>{needs}</ol>' if needs else '<p>Nothing this week.</p>'}"]
    v = f["voice_calls"]
    if v["calls"] or v["calls_week_before"]:
        out.append(f'<h2>Voice calls</h2><p>Calls this week: {v["calls"]}. Minutes: {v["minutes"]}. Repairs reported by voice: {v["repairs_reported_by_voice"]}. Calls in the week before: {v["calls_week_before"]}.</p>')
    if f["still_open"]:
        out.append("<h2>Still open</h2>" + table(f["still_open"], [asset, ("Problem", "problem", False), ("Vendor", "vendor", False), ("Status", "status", False), ("Days open", "days_open", True)], f["still_open_not_listed"]))
    if f["fixed_this_week"]:
        out.append("<h2>Fixed this week</h2>" + table(f["fixed_this_week"], [asset, ("Problem", "problem", False), ("Vendor", "vendor", False), ("Fixed on", "fixed_on", False), ("Cost", lambda r: money(r["cost"]), True)], f["fixed_not_listed"]))
    out.append('<div class="two">' + chart("Repairs reported each week", f["last_8_weeks"], "reported", colour) + chart("Spent on repairs each week (Rs)", f["last_8_weeks"], "spent", colour, lambda n: money(n)[3:]) + "</div>")
    ending = table(f["cover_ending_soon"], [asset, ("Cover", "cover", False), ("Vendor", "vendor", False), ("Ends", "ends", False), ("Days left", "days_left", True)], f["cover_ending_not_listed"]) if f["cover_ending_soon"] else "<p>None in the next 60 days.</p>"
    most = table(f["most_repaired_in_8_weeks"], [asset, ("Times", "times", True), ("Spent", lambda r: money(r["spent"]), True)]) if f["most_repaired_in_8_weeks"] else "<p>No repairs in these weeks.</p>"
    out.append(f'<div class="two"><div><h2>Cover ending soon</h2>{ending}<p class="more">{f["assets_without_cover"]} of {f["assets"]} assets have no warranty or AMC now.</p></div><div><h2>Most repaired in 8 weeks</h2>{most}</div></div>')
    return f"<!doctype html><html lang='en'><meta charset='utf-8'><title>Weekly report</title><style>{CSS.replace('COLOUR', colour)}</style><body>{''.join(out)}</body></html>"


def complaints(words: dict, figures: dict) -> list[str]:
    """What the agent has to put right in its words."""
    if not isinstance(words, dict) or not all(isinstance(words.get(k), str) and words[k].strip() for k in ("headline", "summary")) or not isinstance(words.get("needs"), list):
        return ["words.json needs headline, summary and needs"]
    needs = words["needs"]
    if len(needs) > 3 or not all(isinstance(n, dict) and isinstance(n.get("what"), str) and isinstance(n.get("why"), str) for n in needs):
        return ["needs: at most three, each with what and why"]
    out = [f"{k}: {len(words[k])} characters, at most {most}" for k, most in (("headline", 110), ("summary", 320)) if len(words[k]) > most]
    out += [f"needs: too long: {n['what']}" for n in needs if len(n["what"]) + len(n["why"]) > 220]
    said = " ".join([words["headline"], words["summary"], *(f"{n['what']} {n['why']}" for n in needs)])
    ours, digits = json.dumps(figures, ensure_ascii=False).lower(), lambda t: set(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", t)))  # noqa: E731
    out += [f"{n} is not in figures.json" for n in sorted(digits(said) - digits(ours))]
    return out + [f"write {w} in digits" for w in LETTERS if re.search(rf"\b{w}\b", said.lower()) and not re.search(rf"\b{w}\b", ours)]


def main(figures: str, brand: str, words: str, to: str) -> None:
    f, b, w = (json.load(open(x, encoding="utf-8")) for x in (figures, brand, words))
    if bad := complaints(w, f):
        sys.exit("Please correct words.json:\n- " + "\n- ".join(bad))
    from weasyprint import HTML
    HTML(string=html(f, b, w)).write_pdf(to)
    print(f"made {to}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
