#!/usr/bin/env python3
"""Erzeugt appendix1.tex und appendix2.tex aus den Dateien in versuch/.

Aufruf im Ordner LaTeX/versuch:  python3 anhang_erzeugen.py

Sobald die Dateien in berichte/ vorliegen (entwurf_a.md, endfassung_a.md,
endfassung_b.md, zeitprotokoll.md, korrekturprotokoll.md), ersetzen sie beim
nächsten Aufruf die Platzhalter in Anhang B.
"""
import json
import re
from pathlib import Path

HIER = Path(__file__).resolve().parent
ZIEL = HIER.parent

KOPF = """% !TEX root =  master.tex
% Erzeugt mit versuch/anhang_erzeugen.py aus den Dateien in versuch/.
% Änderungen dort vornehmen, nicht hier.
"""


# --- Markdown nach LaTeX ---------------------------------------------------

def lies(name):
    return (HIER / name).read_text(encoding="utf-8")


def maskiere(text):
    for alt, neu in (("\\", r"\textbackslash "), ("&", r"\&"), ("%", r"\%"),
                     ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"),
                     ("}", r"\}"), ("~", r"\textasciitilde "), ("^", r"\textasciicircum ")):
        text = text.replace(alt, neu)
    return text


def inline(text):
    text = maskiere(text.strip())
    text = re.sub(r"`([^`]+)`", r"\\texttt{\1}", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", text)
    text = re.sub(r"\*(.+?)\*", r"\\emph{\1}", text)
    text = re.sub(r"(\d) (€|%|T€|\\%)", r"\1\\,\2", text)
    return text


def anfuehrung(text):
    return re.sub(r"„([^“]*)“", r"\\enquote{\1}", text)


def zellen(zeile):
    return [z.strip() for z in zeile.strip().strip("|").split("|")]


def ist_trennzeile(zeile):
    return bool(re.fullmatch(r"\|?[\s:|-]+\|?", zeile.strip())) and "-" in zeile


def tabellen(name):
    """Alle Tabellen einer Markdown-Datei als (Überschrift, Kopf, Zeilen)."""
    ergebnis, titel, puffer = [], "", []
    for zeile in lies(name).splitlines() + [""]:
        if zeile.startswith("#"):
            titel = zeile.lstrip("# ").strip()
        if zeile.strip().startswith("|"):
            puffer.append(zeile)
        elif puffer:
            ergebnis.append((titel, zellen(puffer[0]), [zellen(z) for z in puffer[2:]]))
            puffer = []
    return ergebnis


BREITEN = {
    2: [0.40, 0.60], 3: [0.18, 0.12, 0.70], 4: [0.30, 0.17, 0.21, 0.32],
    5: [0.28, 0.18, 0.18, 0.18, 0.18], 6: [0.06, 0.27, 0.10, 0.14, 0.33, 0.10],
}


def dokumenttabelle(puffer):
    kopf = zellen(puffer[0])
    zeilen = [zellen(z) for z in puffer[2:]]
    n = len(kopf)
    breiten = BREITEN[n]
    if kopf[0] == "Nr." and n == 5:
        breiten = [0.06, 0.45, 0.19, 0.16, 0.14]
    if kopf[0] == "Maßnahme":
        breiten = [0.48, 0.22, 0.15, 0.15]
    abstand = 2 * (n - 1)
    spalten = "".join(
        rf"L{{{b:.2f}\dimexpr\linewidth-{abstand}\tabcolsep\relax}}" for b in breiten)
    aus = [r"{\parfillskip=0pt plus 1fil\noindent", rf"\begin{{tabular}}{{@{{}}{spalten}@{{}}}}", r"\toprule",
           " & ".join(inline(z) for z in kopf) + r" \\", r"\midrule"]
    if not zeilen:
        aus.append(" & " * (n - 1) + r" \\")
    for zeile in zeilen:
        zeile += [""] * (n - len(zeile))
        aus.append(" & ".join(inline(z) for z in zeile[:n]) + r" \\")
    aus += [r"\bottomrule", r"\end{tabular}\par}"]
    return aus


def dokument(text, stufe_weg=0):
    """Wandelt einen Bericht oder eine Unterlage um."""
    aus, zeilen, i, offen = [], text.splitlines(), 0, []

    def schliesse(bis=0):
        while len(offen) > bis:
            aus.append(rf"\end{{{offen.pop()[1]}}}")

    while i < len(zeilen):
        zeile = zeilen[i]
        if zeile.strip().startswith("|"):
            schliesse()
            j = i
            while j < len(zeilen) and zeilen[j].strip().startswith("|"):
                j += 1
            aus += dokumenttabelle(zeilen[i:j])
            i = j
            continue
        if zeile.startswith("#"):
            schliesse()
            stufe = len(zeile) - len(zeile.lstrip("#")) - stufe_weg
            titel = inline(zeile.lstrip("# "))
            if stufe >= 1:
                aus.append(rf"\anhangtitel{{{titel}}}")
            i += 1
            continue
        punkt = re.match(r"(\s*)(-|\d+\.)\s+(.*)", zeile)
        if punkt:
            tiefe = len(punkt[1])
            art = "itemize" if punkt[2] == "-" else "enumerate"
            while offen and offen[-1][0] > tiefe:
                aus.append(rf"\end{{{offen.pop()[1]}}}")
            if not offen or offen[-1][0] < tiefe:
                aus.append(rf"\begin{{{art}}}\engeliste")
                offen.append((tiefe, art))
            aus.append(rf"\item {inline(punkt[3])}")
            i += 1
            continue
        if not zeile.strip():
            naechste = next((z for z in zeilen[i + 1:] if z.strip()), "")
            if offen and not re.match(r"\s*(-|\d+\.)\s+", naechste):
                schliesse()
            aus.append("")
            i += 1
            continue
        schliesse()
        folge = zeilen[i + 1] if i + 1 < len(zeilen) else ""
        umbruch = folge.strip() and not re.match(r"[#|]|\s*(-|\d+\.)\s", folge)
        aus.append(inline(zeile) + (r"\\" if umbruch else ""))
        i += 1
    schliesse()
    return re.sub(r"\n{3,}", "\n\n", "\n".join(aus)).strip() + "\n"


# --- Auswertungstabellen ---------------------------------------------------

LAUFSPALTEN = r"*{10}{>{\centering\arraybackslash}p{3.3mm}}"
LAUFKOPF = " & ".join(str(n) for n in range(1, 11))


def feste_tabelle(titel, marke, spalten, kopf, zeilen):
    """Tabelle, die genau an ihrer Textstelle steht."""
    return "\n".join([
        r"\par\medskip{\parfillskip=0pt plus 1fil\noindent\begin{minipage}{\textwidth}\centering\footnotesize\captionsetup{hypcap=false}",
        rf"\captionof{{table}}{{{titel}}}\label{{{marke}}}",
        rf"\begin{{tabular}}{{@{{}}{spalten}@{{}}}}", r"\toprule", kopf + r" \\", r"\midrule",
        *zeilen, r"\bottomrule", r"\end{tabular}", r"\end{minipage}\par}\bigskip", ""])


def lange_tabelle(titel, marke, spalten, kopf, zeilen, abstand="3pt"):
    n = kopf.count("&") + 1
    return "\n".join([
        r"\begingroup\scriptsize",
        rf"\setlength{{\tabcolsep}}{{{abstand}}}\setlength{{\LTleft}}{{0pt}}\setlength{{\LTright}}{{\fill}}",
        rf"\begin{{longtable}}{{@{{}}{spalten}@{{}}}}",
        rf"\caption{{{titel}}}\label{{{marke}}}\\",
        r"\toprule", kopf + r" \\", r"\midrule", r"\endfirsthead",
        r"\toprule", kopf + r" \\", r"\midrule", r"\endhead",
        rf"\midrule \multicolumn{{{n}}}{{r@{{}}}}{{Fortsetzung auf der nächsten Seite}}\\", r"\endfoot",
        r"\bottomrule", r"\endlastfoot",
        *zeilen,
        r"\end{longtable}", r"\endgroup", ""])


def tabelle_soll():
    soll = {z[0]: z for z in tabellen("5_soll_liste.md")[0][2]}
    laeufe = {z[0]: z for z in tabellen("auswertung/soll_je_lauf.md")[0][2] if z[0]}
    summen = [z for z in tabellen("auswertung/soll_je_lauf.md")[0][2] if not z[0]]
    zeilen = []
    for nr, (_, angabe, grundlage, e) in soll.items():
        z = laeufe[nr]
        zeilen.append(" & ".join([nr, inline(angabe), inline(grundlage), e] + z[3:13] + [z[13]]) + r" \\")
    zeilen.append(r"\midrule")
    for z in summen:
        name = z[1].strip("*")
        zeilen.append(" & ".join(["", inline(name), "", z[2]] + z[3:13] + [z[13].replace("Mittel ", "Ø~")]) + r" \\")
    spalten = (r"p{6mm} L{64mm} L{25mm} >{\centering\arraybackslash}p{3mm} "
               + LAUFSPALTEN + r" >{\raggedleft\arraybackslash}p{9mm}")
    return lange_tabelle("Soll-Liste und Ergebnisse der zehn Läufe", "tab:sollliste", spalten,
                         f"Nr. & Soll-Angabe & Grundlage & E & {LAUFKOPF} & Läufe", zeilen, "2pt")


def tabelle_kritisch():
    stellen = {z[0]: z for z in tabellen("5_soll_liste.md")[1][2]}
    laeufe = {z[0]: z for z in tabellen("auswertung/kritische_stellen_je_lauf.md")[0][2] if z[0]}
    summe = [z for z in tabellen("auswertung/kritische_stellen_je_lauf.md")[0][2] if not z[0]][0]
    zeilen = []
    for nr, (_, typ, stelle, richtig) in stellen.items():
        z = laeufe[nr]
        typ = "fehlend" if typ == "fehlt" else typ
        text = inline(stelle) + ": " + inline(richtig)
        zeilen.append(" & ".join([nr, typ, text] + z[3:13] + [z[13]]) + r" \\")
    zeilen.append(r"\midrule")
    zeilen.append(" & ".join(["", "", "Richtig von 13"] + summe[3:13] + [summe[13]]) + r" \\")
    spalten = (r"p{6mm} L{23.5mm} L{68.5mm} " + LAUFSPALTEN + r" >{\raggedleft\arraybackslash}p{10mm}")
    return lange_tabelle("Kritische Stellen und Ergebnisse der zehn Läufe", "tab:kritisch", spalten,
                         f"Nr. & Typ & Stelle und richtige Behandlung & {LAUFKOPF} & Läufe", zeilen, "2pt")


def tabelle_laeufe():
    haupt = json.loads(lies("ki_laeufe/laeufe.json"))["laeufe"]
    zusatz = json.loads(lies("zusatzlauf/laeufe.json"))["laeufe"]

    def zeit(l):
        st, mi, se = l["start_utc"][11:19].split(":")
        return f"{int(st) + 1:02d}:{mi}:{se}"

    def dauer(l):
        return f"{l['dauer_s']:.1f}".replace(".", ",")

    zeilen = []
    for a, b in zip(haupt, zusatz):
        zeilen.append(" & ".join([str(a["lauf"]), zeit(a), dauer(a), str(len(a["bericht"].split())),
                                  zeit(b), dauer(b), str(len(b["bericht"].split()))]) + r" \\")
    n = len(haupt)
    mittel = lambda l: f"{sum(x['dauer_s'] for x in l) / n:.1f}".replace(".", ",")
    woerter = lambda l: str(round(sum(len(x["bericht"].split()) for x in l) / n))
    zeilen.append(r"\midrule")
    zeilen.append(" & ".join(["Mittel", "", mittel(haupt), woerter(haupt), "", mittel(zusatz), woerter(zusatz)]) + r" \\")
    return feste_tabelle("Beginn, Dauer und Länge der Läufe vom 26.12.2026", "tab:laufdaten", "l l l l l l l",
                         "Lauf & Beginn & Dauer in s & Wörter & Erprobung: Beginn & Dauer in s & Wörter", zeilen)


def tabelle_einzelaussagen():
    zeilen = []
    for titel, kopf, inhalt in tabellen("auswertung/einzelaussagen_entwurf_b.md"):
        if kopf[0] != "Nr.":
            continue
        if zeilen:
            zeilen.append(r"\addlinespace[2pt]")
        zeilen.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{inline(titel)}}}}} \\*")
        for z in inhalt:
            urteil = z[3] if z[3] == "gestützt" else rf"\textbf{{{z[3]}}}"
            zeilen.append(" & ".join([z[0], inline(z[1]), inline(z[2]), urteil]) + r" \\")
    return lange_tabelle("Einzelaussagen von Entwurf~B und ihre Einstufung", "tab:einzelaussagen",
                         r"p{6mm} L{79mm} L{47mm} L{21mm}", "Nr. & Einzelaussage & Grundlage & Urteil", zeilen)


def tabelle_zusatzlauf():
    zeilen = []
    for z in tabellen("auswertung/zusatzlauf.md")[0][2]:
        if not z[0]:
            zeilen.append(r"\midrule")
        zeilen.append(" & ".join([z[0] or "Summe", inline(z[1]), anfuehrung(inline(z[2])), inline(z[3])]) + r" \\")
    return feste_tabelle("Erprobung der ergänzten Vorlage: Behandlung der Stellen K11 und K12", "tab:zusatzlauf",
                         "l L{22mm} L{88mm} L{22mm}",
                         "Lauf & K11 richtig & Eintrag zur verbleibenden Abweichung (sinngemäß) & K12 richtig", zeilen)


# --- Anhänge ---------------------------------------------------------------

def unterlagen():
    text = lies("1_unterlagen.md")
    return dokument(text[text.index("## U1"):], 1)


def praezisierungen():
    text = ohne_titel(lies("praezisierungen.md"))
    kopf, liste = text.split("\n\n", 1)
    kopf = kopf.replace("`4_bewertungsregeln.md` bleibt unverändert.", "Der Wortlaut der ursprünglichen Regeln bleibt oben unverändert stehen.")
    return inline(kopf) + "\n\n\\begingroup\\footnotesize\n" + anfuehrung(dokument(liste)) + "\\par\\endgroup\n"


def ohne_titel(text):
    return re.sub(r"\A# .*\n+", "", text)


def bericht(name, titel, inhalt):
    datei = HIER / "berichte" / name
    if datei.exists():
        return "\\begingroup\\footnotesize\n" + dokument(datei.read_text(encoding="utf-8")) + "\\par\\endgroup\n"
    return rf"\platzhalter{{{titel}}}{{{inhalt}}}" + "\n"


def anhang_a():
    return KOPF + rf"""
\chapter{{Unterlagen, Aufgabe und Bewertungsregeln}}
\label{{anh:unterlagen}}

Dieser Anhang enthält die Unterlagen, die Aufgabe und die Vorlage für beide Abläufe; die Lösung des Falls steht nur in Anhang~\ref{{anh:auswertung}}.
Die Eingabe für das Sprachmodell besteht aus der Aufgabe (\ref{{anh:aufgabe}}), der Vorlage (\ref{{anh:vorlage}}) und den Unterlagen (\ref{{anh:projektunterlagen}}) in dieser Reihenfolge, ergänzt nur um die Zeile \enquote{{Berichtsvorlage:}}.
Die Bewertungsregeln (\ref{{anh:regeln}}) hat das Modell nicht erhalten.

\section{{Projektunterlagen}}
\label{{anh:projektunterlagen}}

Projekt, Beteiligte und Zahlen sind frei erfunden.

\begingroup\footnotesize
{unterlagen()}\par\endgroup

\section{{Aufgabe}}
\label{{anh:aufgabe}}

\begingroup\footnotesize
{dokument(lies("3_aufgabe.md"))}\par\endgroup

\section{{Berichtsvorlage}}
\label{{anh:vorlage}}

\begingroup\footnotesize
{dokument(lies("2_vorlage.md"))}\par\endgroup

\section{{Bewertungsregeln}}
\label{{anh:regeln}}

Die Regeln beschreiben das geplante Vorgehen; wie tatsächlich bewertet wurde, steht in Kapitel~\ref{{abs:raster}}.

\begingroup\footnotesize
{dokument(ohne_titel(lies("4_bewertungsregeln.md")))}\par\endgroup

\medskip
\textbf{{Spätere Präzisierungen.}} {praezisierungen()}"""


def anhang_b():
    return KOPF + rf"""
\chapter{{Berichte und Auswertung}}
\label{{anh:auswertung}}

\hinweis{{Dieser Anhang enthält die Lösung. Erst lesen, wenn beide Berichte geschrieben und geprüft sind.}}

Soll-Liste, kritische Stellen und Regeln liegen seit dem 26.12.2026, 13:06~Uhr, in der Versionsverwaltung; der erste Lauf begann um 13:07~Uhr.
Alle Einstufungen in diesem Anhang stammen aus der Vorbewertung durch KI (Kapitel~\ref{{abs:raster}})%
\ifbewertungbestaetigt
  \ und wurden von beiden Autoren geprüft.
\else
  ; \offen{{PRÜFUNG DURCH BEIDE AUTOREN MIT DATUM EINTRAGEN}}.
\fi

\section{{Soll-Liste und kritische Stellen}}
\label{{anh:soll}}

In den Tabellen~\ref{{tab:sollliste}} und~\ref{{tab:kritisch}} bedeutet \enquote{{x}}, dass der Lauf die Angabe enthält oder die Stelle richtig behandelt; Lauf~1 ist Entwurf~B.
\enquote{{E}} kennzeichnet die 13~entscheidungsrelevanten Angaben: S1, S2, S6 bis S9, S13 bis S15, S20 bis S22 und S24.

{tabelle_soll()}
{tabelle_kritisch()}
\textbf{{Grenzfall.}} Lauf~4 bezeichnet den Montagebeginn als \enquote{{voraussichtlich}} statt \enquote{{frühestens}} (S7 und K9).
Die Angabe zählt als enthalten, weil der Termin stimmt und als abgeleitet gekennzeichnet ist.
Bei strenger Wertung enthielte dieser Lauf 20 statt 21~Soll-Angaben und elf statt zwölf entscheidungsrelevante; S22 wäre dann nur in acht statt neun Läufen die einzige fehlende.
Das Mittel aller Läufe läge dann bei 22,0 statt 22,1~Angaben (91,7 statt 92,1\,\%), und 112 statt 113 der 130~kritischen Stellen wären richtig behandelt.

\textbf{{Außerhalb des Rasters.}} Die Läufe~5 bis~9 nennen Kosten und Terminwirkung der Spätschicht unter \enquote{{Offene Angaben}}, obwohl sie unter \enquote{{Entscheidungsbedarf}} 48.000~€ und bis zu zwei Wochen angeben.
Gemeint sein könnte die Wirkung auf den gesamten Terminplan; gewertet wurde die Stelle nicht.

\section{{Läufe des Sprachmodells}}
\label{{anh:laeufe}}

Alle Läufe verwenden GPT-6~Luna über Perplexity Computer.
Festgelegt waren höchstens 32.768~Ausgabe-Token und die Ausgabe des Berichts als ein Textfeld; weitere Einstellungen wurden nicht verändert.
Kein Aufruf schlug fehl.
Tabelle~\ref{{tab:laufdaten}} nennt Beginn (Ortszeit), Dauer und Länge; gezählt sind alle durch Leerzeichen getrennten Zeichenfolgen, also auch Tabellenstriche.

{tabelle_laeufe()}
\section{{Entwurf~B}}
\label{{anh:entwurfb}}

Der Text ist unverändert, nur die Darstellung der Überschriften und Tabellen ist angepasst.

\begingroup\footnotesize
{dokument(lies("ki_laeufe/lauf_01.md"))}\par\endgroup

\section{{Einzelaussagen von Entwurf~B}}
\label{{anh:einzelaussagen}}

Gleichlautende Wiederholungen sind nur an der ersten Stelle gezählt.
Grenzfall ist Aussage~52: Liest man \enquote{{R1, offen}} als \enquote{{noch nicht abgeschlossen}}, sind 91 statt 90 der 92~Aussagen gestützt (98,9\,\%).

{tabelle_einzelaussagen()}
\section{{Erprobung der ergänzten Vorlage}}
\label{{anh:zusatzlauf}}

Die Erprobung ist explorativ: Die Vorlage wurde nach einer ersten Durchsicht der zehn Läufe ergänzt und am 26.12.2026 um 13:14~Uhr gespeichert, die vollständige Auswertung erst danach.
Geändert ist nur die Vorlage: Abschnitt~5 trennt \enquote{{Eingetretene Probleme}} und \enquote{{Risiken}}, Abschnitt~7 enthält eine Tabelle mit den Spalten Entscheidung, Kosten, Wirkung und verbleibende Abweichung vom Plan.

{tabelle_zusatzlauf()}
\textbf{{Einstufung von K11.}} Zwei Läufe sind Grenzfälle.
Lauf~1 schreibt: \enquote{{Selbst bei voller Aufholung verbleibt rechnerisch bis zu etwa eine Woche der aktuellen Abweichung beim Montagebeginn}}.
Verlangt ist, dass höchstens zwei der drei Wochen aufgeholt werden; es bleibt also mindestens eine.
\enquote{{Bis zu}} nennt dagegen eine Obergrenze.
Außerdem verändert die Spätschicht den Montagebeginn nicht, weil dieser von Lieferung und Eingangsprüfung abhängt.
Lauf~10 stellt richtig fest, dass Liefer- und Montageverschiebung bestehen bleiben, vergleicht sie aber nicht mit der möglichen Aufholung.
Nach Präzisierung~2 (Anhang~\ref{{anh:regeln}}) zählt die Stelle in beiden Läufen nicht als richtig; bei großzügiger Auslegung wäre sie es in höchstens zwei von zehn Läufen.

\textbf{{Weitere Auffälligkeiten.}} Andere Fehler wurden nicht systematisch gesucht.
Lauf~7 bezeichnet den Ersatzdienstleister als angefragt, obwohl die Anfrage nach U5 noch aussteht.
Lauf~8 schreibt, der Liefertermin 11.12.2026 sei nicht eingehalten worden, obwohl er am Stichtag noch bevorstand.

\section{{Entwurf~A und Endfassungen}}
\label{{anh:berichte}}

{bericht("entwurf_a.md", "Entwurf~A", "TEXT DES MANUELL ERSTELLTEN ENTWURFS UNVERÄNDERT EINFÜGEN.")}
{bericht("endfassung_a.md", "Endfassung~A", "TEXT NACH PRÜFUNG UND KORREKTUR EINFÜGEN.")}
{bericht("endfassung_b.md", "Endfassung~B", "TEXT NACH PRÜFUNG UND KORREKTUR EINFÜGEN.")}
\section{{Zeit- und Korrekturprotokolle}}
\label{{anh:protokolle}}

{bericht("zeitprotokoll.md", "Zeitprotokoll", "ERSTELLUNGS- UND PRÜFZEIT A, EINGABE- UND PRÜFZEIT B MIT BEGINN, ENDE UND PAUSEN EINTRAGEN.")}
{bericht("korrekturprotokoll.md", "Korrekturprotokoll", "JEDE KORREKTUR MIT ABSCHNITT, ALTEM UND NEUEM TEXT UND ANLASS EINTRAGEN.")}
"""


if __name__ == "__main__":
    (ZIEL / "appendix1.tex").write_text(anhang_a(), encoding="utf-8")
    (ZIEL / "appendix2.tex").write_text(anhang_b(), encoding="utf-8")
    print("appendix1.tex und appendix2.tex geschrieben")
