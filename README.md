# Redderse online

Veranstaltungskalender für Redderse – die Termine kommen automatisch aus dem Google Kalender.

## So funktioniert's

1. Ihr pflegt die Termine ganz normal im **Google Kalender** (am PC oder in der Handy-App).
2. Alle 30 Minuten holt GitHub die öffentlichen Termine und aktualisiert die Seite.
3. **Private Termine erscheinen nie auf der Seite.**

| Im Google Kalender | Auf der Seite |
|---|---|
| Sichtbarkeit „Standard“ oder „Öffentlich“ | wird angezeigt |
| Sichtbarkeit **„Privat“** | wird **nicht** angezeigt |
| `#intern` in der Beschreibung | wird **nicht** angezeigt |
| Termin abgesagt / gelöscht | verschwindet |
| Wöchentlicher Serientermin | erscheint unter „Wöchentliche Termine“ |

**Tipp „Entwurf“:** Neuen Termin erst auf „Privat“ stellen. Wenn alles stimmt, auf „Standard“ umstellen – dann wird er veröffentlicht.

## Kalender-Link eintragen (einmalig)

1. Google Kalender öffnen → beim Kalender auf ⋮ → **Einstellungen und Freigabe**.
2. Unter „Zugriffsberechtigungen“: **„Öffentlich freigeben“** anhaken (Alle Termindetails anzeigen).
3. Unter „Kalender integrieren“ die **„Öffentliche Adresse im iCal-Format“** kopieren.
   ⚠️ **Nicht** die „Geheime Adresse im iCal-Format“ – die zeigt auch private Termine. (Das Skript bricht bei der geheimen Adresse sicherheitshalber ab.)
4. Hier auf GitHub die Datei `einstellungen.json` öffnen → Stift-Symbol → Link zwischen die Anführungszeichen bei `"url"` einfügen → **Commit changes**.

Mehrere Kalender (z. B. einer pro Verein) gehen auch:

```json
{
  "kalender": [
    { "url": "https://calendar.google.com/calendar/ical/.../public/basic.ics", "kategorie": "Feuerwehr" },
    { "url": "https://calendar.google.com/calendar/ical/.../public/basic.ics", "kategorie": "" }
  ],
  "tage_zurueck": 60,
  "tage_voraus": 400
}
```

Mögliche Kategorien: `Kapelle`, `Feuerwehr`, `Vereine`, `Ortsrat`, `Dorfleben`.

## Beschreibung eines Termins (optional)

Im Beschreibungsfeld des Google-Termins kann man Extras angeben, jeweils in einer eigenen Zeile:

```
Kategorie: Feuerwehr
Untertitel: anschließend Grünkohlessen
Uhrzeit: Bei Einbruch der Dunkelheit
Hier steht der motivierende Text, der auf der Seite beim Drüberfahren erscheint.
```

- **Kategorie** – für die Filter. Fehlt sie, wird sie aus dem Titel geraten (sonst „Dorfleben“).
- **Untertitel** – kleiner Zusatz unter dem Titel.
- **Uhrzeit** – für ganztägige Termine ohne feste Uhrzeit.
- Alles andere ist der **Motivationstext** („Warum mitmachen?“).

## Formular „Mitmachen & Ideen“ einrichten (einmalig, ca. 5 Minuten)

Bewohner können Ideen, Hinweise oder „Ich möchte mitmachen“ senden – anonym oder mit Namen. Die Meldungen landen als neue Zeilen in einer Google-Tabelle des Ortsrats.

1. Neue Google-Tabelle anlegen, z. B. „Redderse Live – Meldungen“.
2. In der Tabelle: **Erweiterungen → Apps Script**.
3. Den vorhandenen Code löschen und den Inhalt von [`google-skript/Formular.gs`](google-skript/Formular.gs) einfügen → Speichern.
4. **Bereitstellen → Neue Bereitstellung** → Typ **Web-App**:
   - Ausführen als: **Ich**
   - Zugriff: **Jeder**
   → **Bereitstellen** und den Zugriff erlauben.
5. Die angezeigte **Web-App-URL** kopieren (endet auf `/exec`).
6. Hier auf GitHub `einstellungen.json` öffnen → Stift → URL bei `"formular_url"` einfügen → **Commit changes**.

**Benachrichtigung per E-Mail:** Im Skript oben bei `const BENACHRICHTIGEN = "";` die E-Mail-Adresse(n) eintragen (z. B. die künftige Ortsrat-Adresse), speichern und unter **Bereitstellen → Bereitstellungen verwalten → Bearbeiten → Version: Neue Version** neu bereitstellen.
**Ortsrat einbinden:** Die Tabelle über „Freigeben“ mit den Ortsratsmitgliedern teilen. Spalte „Status“ (neu / in Arbeit / erledigt) und „Notiz Ortsrat“ helfen beim Nachhalten.

## Sofort veröffentlichen

Nicht 30 Minuten warten? Auf GitHub → **Actions** → „Kalender aktualisieren & veröffentlichen“ → **Run workflow**. Nach ca. 1 Minute ist die Seite aktuell.

## Dateien

- `index.html` – die Seite
- `daten/termine.json` – die aktuellen Termine (wird automatisch erzeugt)
- `einstellungen.json` – Kalender-Link(s) und Formular-Adresse
- `google-skript/Formular.gs` – Skript für die Google-Tabelle mit den Meldungen
- `scripts/kalender.py` – holt die Termine und filtert private heraus
- `bilder/` – Wappen und Dorf-Zeichnung aus dem Flyer
