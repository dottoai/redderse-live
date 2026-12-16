"""
Redderse Live – Termine aus dem Google Kalender holen.

Liest die öffentlichen Kalender-Links aus einstellungen.json, lässt private
Termine weg und schreibt die öffentlichen Termine nach daten/termine.json.

- Termine mit Sichtbarkeit "Privat" (CLASS:PRIVATE/CONFIDENTIAL) werden nie übernommen.
- Leere Platzhalter wie "Beschäftigt"/"Busy" ebenfalls nicht.
- Steht "#intern" in der Beschreibung, bleibt der Termin auch intern.
- Wöchentliche Serientermine landen unter "Wöchentliche Termine".

Ist kein Link eingetragen, bleibt daten/termine.json unverändert.
Schlägt der Abruf fehl, bricht das Skript ab, ohne die Datei zu überschreiben.
"""

import html
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "einstellungen.json"
OUT = ROOT / "daten" / "termine.json"
TZ = ZoneInfo("Europe/Berlin")

PLACEHOLDER_TITLES = {"busy", "beschäftigt", "besetzt", "privat", "private", "termin", "nicht verfügbar"}

GROUPS = {
    "kapelle": "kapelle", "kirche": "kapelle",
    "feuerwehr": "feuerwehr", "ffw": "feuerwehr",
    "vereine": "vereine", "verein": "vereine", "ssg": "vereine", "drk": "vereine", "liederkranz": "vereine",
    "ortsrat": "ortsrat",
    "dorfleben": "dorf", "dorf": "dorf",
}

GUESS = [
    (r"gottesdienst|kapelle|osterkörbchen|andacht", "kapelle"),
    (r"feuerwehr|ffw|gerätehaus|jugendfeuerwehr", "feuerwehr"),
    (r"ortsrat|ortsbegehung|stuhlkreis|räumt auf", "ortsrat"),
    (r"ssg|drk|liederkranz|turnen|fitness|yoga|tischtennis", "vereine"),
]

WEEKDAYS = {"MO": 1, "TU": 2, "WE": 3, "TH": 4, "FR": 5, "SA": 6, "SU": 0}


def clean_text(value):
    """Google-Beschreibungen enthalten oft HTML – in reinen Text umwandeln."""
    text = str(value or "")
    text = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\xa0", " ")
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def parse_description(raw):
    """Liest Kategorie, Untertitel und Uhrzeit-Hinweis aus der Beschreibung, der Rest ist der Motivationstext."""
    info = {"group": None, "desc": None, "timeText": None, "pitch": None}
    rest = []
    for line in clean_text(raw).splitlines():
        m = re.match(r"^(kategorie|untertitel|info|uhrzeit)\s*:\s*(.+)$", line, flags=re.I)
        if m:
            key, val = m.group(1).lower(), m.group(2).strip()
            if key == "kategorie":
                info["group"] = GROUPS.get(val.lower())
            elif key in ("untertitel", "info"):
                info["desc"] = val
            else:
                info["timeText"] = val
        elif line:
            rest.append(line)
    pitch = " ".join(rest).replace("#intern", "").strip()
    info["pitch"] = pitch or None
    return info


def guess_group(title, place):
    hay = f"{title} {place or ''}".lower()
    for pattern, group in GUESS:
        if re.search(pattern, hay):
            return group
    return "dorf"


def is_public(comp):
    cls = str(comp.get("CLASS", "PUBLIC")).upper()
    if cls in ("PRIVATE", "CONFIDENTIAL"):
        return False
    title = str(comp.get("SUMMARY", "")).strip()
    if not title or title.lower() in PLACEHOLDER_TITLES:
        return False
    if "#intern" in str(comp.get("DESCRIPTION", "")).lower():
        return False
    status = str(comp.get("STATUS", "")).upper()
    if status == "CANCELLED":
        return False
    return True


def to_local(value):
    """Gibt (Datum, Uhrzeit oder None) in deutscher Zeit zurück."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=TZ)
        value = value.astimezone(TZ)
        return value.date(), value.strftime("%H:%M")
    return value, None


def clean_place(loc):
    loc = str(loc or "").strip()
    loc = re.sub(r",?\s*(Deutschland|Germany)$", "", loc)
    return loc or None


def base_fields(comp, default_group):
    title = str(comp.get("SUMMARY")).strip()
    place = clean_place(comp.get("LOCATION"))
    info = parse_description(comp.get("DESCRIPTION"))
    group = info["group"] or default_group or guess_group(title, place)
    return title, place, info, group


def fetch(url):
    url = url.strip()
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if "/private-" in url:
        raise SystemExit(
            "Abbruch: Das ist die GEHEIME Kalenderadresse (enthält 'private-'). "
            "Bitte nur die ÖFFENTLICHE Adresse im iCal-Format eintragen."
        )
    req = urllib.request.Request(url, headers={"User-Agent": "Redderse-Live-Kalender/1.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def weekly_rule(comp):
    rrule = comp.get("RRULE")
    if not rrule:
        return None
    if rrule.get("FREQ", [""])[0] != "WEEKLY":
        return None
    interval = int(rrule.get("INTERVAL", [1])[0])
    if interval > 2:
        return None
    until = rrule.get("UNTIL", [None])[0]
    if until is not None:
        until_date = until.date() if isinstance(until, datetime) else until
        if until_date < date.today():
            return "ended"
    return rrule, interval


def main():
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    calendars = [c for c in settings.get("kalender", []) if str(c.get("url", "")).strip()]
    if not calendars:
        print("Kein Kalender-Link in einstellungen.json – Termine bleiben unverändert.")
        return

    today = date.today()
    start = today - timedelta(days=int(settings.get("tage_zurueck", 60)))
    end = today + timedelta(days=int(settings.get("tage_voraus", 400)))

    termine, woechentlich, seen = [], [], set()

    for cal in calendars:
        default_group = GROUPS.get(str(cal.get("kategorie", "")).lower())
        ical = icalendar.Calendar.from_ical(fetch(cal["url"]))

        # 1) Wöchentliche Serien -> "Wöchentliche Termine"
        weekly_uids = set()
        for comp in ical.walk("VEVENT"):
            rule = weekly_rule(comp)
            if rule is None:
                continue
            weekly_uids.add(str(comp.get("UID")))
            if rule == "ended" or not is_public(comp):
                continue
            rrule, interval = rule
            title, place, info, group = base_fields(comp, default_group)
            d0, t0 = to_local(comp.get("DTSTART").dt)
            t1 = to_local(comp.get("DTEND").dt)[1] if comp.get("DTEND") else None
            days = [WEEKDAYS[d[-2:]] for d in rrule.get("BYDAY", [])] or [(d0.isoweekday()) % 7]
            for wd in days:
                item = {"weekday": wd, "title": title, "from": t0, "to": t1, "place": place, "group": group}
                if interval == 2:
                    item["note"] = "zweiwöchentlich"
                if info["pitch"]:
                    item["pitch"] = info["pitch"]
                woechentlich.append(item)

        # 2) Alle anderen Termine (auch monatliche/jährliche Serien, aufgelöst)
        for occ in recurring_ical_events.of(ical).between(start, end):
            if str(occ.get("UID")) in weekly_uids or not is_public(occ):
                continue
            title, place, info, group = base_fields(occ, default_group)
            d0, t0 = to_local(occ.get("DTSTART").dt)
            item = {"date": d0.isoformat(), "time": t0}
            if occ.get("DTEND") and t0:
                d1, t1 = to_local(occ.get("DTEND").dt)
                if d1 == d0 or (d1 - d0).days == 1:
                    item["end"] = t1
            item["title"] = title
            if info["desc"]:
                item["desc"] = info["desc"]
            if info["timeText"]:
                item["timeText"] = info["timeText"]
            item["place"] = place
            item["group"] = group
            if info["pitch"]:
                item["pitch"] = info["pitch"]
            key = (item["date"], item["time"], title)
            if key not in seen:
                seen.add(key)
                termine.append(item)

    termine.sort(key=lambda e: (e["date"], e["time"] or "00:00", e["title"]))
    woechentlich.sort(key=lambda w: ((w["weekday"] - 1) % 7, w["from"] or "99:99", w["title"]))

    new = {"quelle": "google", "termine": termine, "woechentlich": woechentlich}
    old = {}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
    if {k: old.get(k) for k in new} == new:
        print(f"Keine Änderungen ({len(termine)} Termine, {len(woechentlich)} wöchentlich).")
        return

    new = {"stand": datetime.now(TZ).isoformat(timespec="minutes"), **new}
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Aktualisiert: {len(termine)} Termine, {len(woechentlich)} wöchentliche Termine.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as err:  # Abruf/Parsing fehlgeschlagen -> alte Daten behalten
        print(f"Fehler beim Laden des Kalenders: {err}", file=sys.stderr)
        sys.exit(1)
