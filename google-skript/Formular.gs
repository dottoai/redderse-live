/**
 * Redderse Live – Formular „Mitmachen & Ideen“
 *
 * Nimmt die Meldungen von der Webseite entgegen und schreibt sie
 * als neue Zeile in das Tabellenblatt „Meldungen“ dieser Google-Tabelle.
 * Einrichtung: siehe README.md, Abschnitt „Formular Mitmachen & Ideen“.
 */

const BLATT = "Meldungen";

// ID der Google-Tabelle (aus der Adresse: .../spreadsheets/d/<ID>/edit).
// Leer lassen, wenn das Skript direkt in der Tabelle (Erweiterungen → Apps Script) steckt.
const TABELLE_ID = "";

// Optional: E-Mail-Adresse(n), die bei jeder neuen Meldung benachrichtigt werden.
// Mehrere Adressen mit Komma trennen. Leer lassen = keine E-Mail.
const BENACHRICHTIGEN = "";
const SPALTEN = ["Eingang", "Art", "Bereich", "Nachricht", "Name", "Kontakt", "Anonym", "Status", "Notiz Ortsrat"];

function doPost(e) {
  const p = (e && e.parameter) || {};

  // Spam-Schutz: verstecktes Feld muss leer sein, Nachricht muss Inhalt haben
  if (p.website || !String(p.nachricht || "").trim()) return antwort_({ ok: true });

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const tabelle = tabelle_();
    const blatt = tabelle.getSheetByName(BLATT) || tabelle.insertSheet(BLATT);
    if (blatt.getLastRow() === 0) {
      blatt.appendRow(SPALTEN);
      blatt.getRange(1, 1, 1, SPALTEN.length).setFontWeight("bold");
      blatt.setFrozenRows(1);
    }
    blatt.appendRow([
      new Date(),
      text_(p.art, 40),
      text_(p.bereich, 80),
      text_(p.nachricht, 3000),
      text_(p.name, 100),
      text_(p.kontakt, 150),
      p.anonym === "ja" ? "ja" : "nein",
      "neu",
      ""
    ]);
  } finally {
    lock.releaseLock();
  }

  if (BENACHRICHTIGEN) {
    const wer = p.anonym === "ja" ? "anonym" : [p.name, p.kontakt].filter(String).join(", ") || "ohne Angabe";
    MailApp.sendEmail({
      to: BENACHRICHTIGEN,
      subject: "Redderse Live: neue Meldung (" + text_(p.art, 40) + ")",
      body: "Art: " + text_(p.art, 40) + (p.bereich ? "\nBereich: " + text_(p.bereich, 80) : "") +
            "\nVon: " + wer + "\n\n" + text_(p.nachricht, 3000) +
            "\n\nAlle Meldungen: " + tabelle_().getUrl()
    });
  }
  return antwort_({ ok: true });
}

function tabelle_() {
  return TABELLE_ID ? SpreadsheetApp.openById(TABELLE_ID) : SpreadsheetApp.getActiveSpreadsheet();
}

// Kurzer Test im Browser: zeigt nur, dass das Skript läuft
function doGet() {
  return antwort_({ ok: true, info: "Redderse Live Formular ist aktiv." });
}

// Kürzen und verhindern, dass Eingaben als Tabellenformel ausgeführt werden
function text_(wert, max) {
  let t = String(wert || "").trim().slice(0, max);
  if (/^[=+\-@]/.test(t)) t = "'" + t;
  return t;
}

function antwort_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
