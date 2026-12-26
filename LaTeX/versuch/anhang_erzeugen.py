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
    5: [0.28, 0.18, 0.18, 0.18, 0.18], 6: [0.06, 0.29, 0.10, 0.12, 0.33, 0.10],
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
    spalten = "".join(
        rf"L{{\dimexpr{b:.2f}\linewidth-2\tabcolsep}}" for b in breiten)
    aus = [rf"\begin{{tabular}}{{@{{}}{spalten}@{{}}}}", r"\toprule",
           " & ".join(inline(z) for z in kopf) + r" \\", r"\midrule"]
    if not zeilen:
        aus.append(" & " * (n - 1) + r" \\")
    for zeile in zeilen:
        zeile += [""] * (n - len(zeile))
        aus.append(" & ".join(inline(z) for z in zeile[:n]) + r" \\")
    aus += [r"\bottomrule", r"\end{tabular}\par"]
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

LAUFSPALTEN = r"*{10}{>{\centering\arraybackslash}p{2.7mm}}"
LAUFKOPF = " & ".join(str(n) for n in range(1, 11))


def lange_tabelle(titel, marke, spalten, kopf, zeilen, abstand="3pt"):
    n = kopf.count("&") + 1
    return "\n".join([
        r"\begingroup\scriptsize",
        rf"\setlength{{\tabcolsep}}{{{abstand}}}\setlength{{\LTleft}}{{0pt}}\setlength{{\LTright}}{{0pt}}",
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
        zeilen.append(" & ".join(["", inline(name), "", ""] + z[3:13] + [z[13].replace("Mittel ", "Ø~")]) + r" \\")
    spalten = (r"p{6mm} L{57mm} L{24mm} >{\centering\arraybackslash}p{3mm} "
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
    spalten = (r"p{6mm} L{21mm} L{63mm} " + LAUFSPALTEN + r" >{\raggedleft\arraybackslash}p{10mm}")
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
    kopf = "\n".join([r"\begin{table}[htbp]", r"\centering\footnotesize",
                      r"\caption{Beginn, Dauer und Länge der Läufe vom 26.12.2026}", r"\label{tab:laufdaten}",
                      r"\begin{tabular}{@{}l l l l l l l@{}}", r"\toprule",
                      r"Lauf & Beginn & Dauer in s & Wörter & Zusatzlauf: Beginn & Dauer in s & Wörter \\", r"\midrule"])
    return kopf + "\n" + "\n".join(zeilen) + "\n" + r"\bottomrule" + "\n" + r"\end{tabular}" + "\n" + r"\end{table}" + "\n"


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
                         r"p{6mm} L{77mm} L{47mm} L{21mm}", "Nr. & Einzelaussage & Grundlage & Urteil", zeilen)


def tabelle_zusatzlauf():
    zeilen = []
    for z in tabellen("auswertung/zusatzlauf.md")[0][2]:
        if not z[0]:
            continue
        zeilen.append(" & ".join([z[0], z[1], inline(z[2]), z[3]]) + r" \\")
    return "\n".join([r"\begin{table}[htbp]", r"\centering\footnotesize",
                      r"\caption{Zusatzlauf: Behandlung der Stellen K11 und K12}", r"\label{tab:zusatzlauf}",
                      r"\begin{tabular}{@{}l L{22mm} L{88mm} L{22mm}@{}}", r"\toprule",
                      r"Lauf & K11 richtig & Eintrag zur verbleibenden Abweichung (sinngemäß) & K12 richtig \\",
                      r"\midrule", *zeilen, r"\bottomrule", r"\end{tabular}", r"\end{table}", ""])


# --- Anhänge ---------------------------------------------------------------

def unterlagen():
    text = lies("1_unterlagen.md")
    return dokument(text[text.index("## U1"):], 1)


def ohne_titel(text):
    return re.sub(r"\A# .*\n+", "", text)


def bericht(name, titel, inhalt):
    datei = HIER / "berichte" / name
    if datei.exists():
        return "\\begingroup\\footnotesize\n" + dokument(datei.read_text(encoding="utf-8")) + "\\endgroup\n"
    return rf"\platzhalter{{{titel}}}{{{inhalt}}}" + "\n"


def anhang_a():
    return KOPF + rf"""
\chapter{{Unterlagen, Aufgabe und Bewertungsregeln}}
\label{{anh:unterlagen}}

Dieser Anhang enthält alles, was beide Autoren und das Sprachmodell erhalten haben; er enthält keine Lösung.
Die Eingabe für das Sprachmodell besteht aus der Aufgabe (\ref{{anh:aufgabe}}), der Vorlage (\ref{{anh:vorlage}}) und den Unterlagen (\ref{{anh:projektunterlagen}}) in dieser Reihenfolge, ergänzt nur um die Zeile \enquote{{Berichtsvorlage:}}.

\section{{Projektunterlagen}}
\label{{anh:projektunterlagen}}

Projekt, Beteiligte und Zahlen sind frei erfunden.

\begingroup\footnotesize
{unterlagen()}\endgroup

\section{{Aufgabe}}
\label{{anh:aufgabe}}

\begingroup\footnotesize
{dokument(lies("3_aufgabe.md"))}\endgroup

\section{{Berichtsvorlage}}
\label{{anh:vorlage}}

\begingroup\footnotesize
{dokument(lies("2_vorlage.md"))}\endgroup

\section{{Bewertungsregeln}}
\label{{anh:regeln}}

\begingroup\footnotesize
{dokument(ohne_titel(lies("4_bewertungsregeln.md")))}\endgroup
"""


def anhang_b():
    return KOPF + rf"""
\chapter{{Berichte und Auswertung}}
\label{{anh:auswertung}}

\hinweis{{Dieser Anhang enthält die Lösung. Erst lesen, wenn beide Berichte geschrieben und geprüft sind.}}

Soll-Liste, kritische Stellen und Bewertungsregeln wurden am 26.12.2026 um 13:06~Uhr in der Versionsverwaltung gespeichert; der erste Lauf begann um 13:07~Uhr.
Die Einstufungen in diesem Anhang stammen aus der Vorbewertung durch KI (Kapitel~\ref{{abs:raster}}).

\section{{Soll-Liste und kritische Stellen}}
\label{{anh:soll}}

In den Tabellen~\ref{{tab:sollliste}} und~\ref{{tab:kritisch}} bedeutet \enquote{{x}}, dass der Lauf die Angabe enthält oder die Stelle richtig behandelt; \enquote{{E}} kennzeichnet entscheidungsrelevante Angaben.
Lauf~1 ist Entwurf~B.

{tabelle_soll()}
{tabelle_kritisch()}
Grenzfall: Lauf~4 bezeichnet den Montagebeginn als \enquote{{voraussichtlich}} statt \enquote{{frühestens}} (S7).
Bei strenger Wertung hätte er 20 statt 21~Angaben, das Mittel aller Läufe läge bei 22,0 statt 22,1.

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
{dokument(lies("ki_laeufe/lauf_01.md"))}\endgroup

\section{{Einzelaussagen von Entwurf~B}}
\label{{anh:einzelaussagen}}

Gleichlautende Wiederholungen sind nur an der ersten Stelle gezählt.
Grenzfall ist Aussage~52: Liest man \enquote{{R1, offen}} als \enquote{{noch nicht abgeschlossen}}, sind 91 statt 90 der 92~Aussagen gestützt (98,9\,\%).

{tabelle_einzelaussagen()}
\section{{Zusatzlauf mit ergänzter Vorlage}}
\label{{anh:zusatzlauf}}

Der Zusatzlauf wurde erst nach der Auswertung der zehn Läufe festgelegt.
Geändert ist nur die Vorlage: Abschnitt~5 trennt \enquote{{Eingetretene Probleme}} und \enquote{{Risiken}}, Abschnitt~7 enthält eine Tabelle mit den Spalten Entscheidung, Kosten, Wirkung und verbleibende Abweichung vom Plan.
Lauf~1 zählt bei K11 als richtig, ist aber ungenau: Bei voller Aufholung bleibt mindestens eine Woche, nicht \enquote{{bis zu}} einer Woche.
Lauf~7 enthält einen neuen Fehler: Er bezeichnet den Ersatzdienstleister als angefragt, obwohl die Anfrage nach U5 noch aussteht.

{tabelle_zusatzlauf()}
\section{{Entwurf~A und Endfassungen}}
\label{{anh:berichte}}

{bericht("entwurf_a.md", "Entwurf~A", "Text des manuell erstellten Entwurfs, unverändert.")}
{bericht("endfassung_a.md", "Endfassung~A", "Text nach Prüfung und Korrektur.")}
{bericht("endfassung_b.md", "Endfassung~B", "Text nach Prüfung und Korrektur.")}
\section{{Zeit- und Korrekturprotokolle}}
\label{{anh:protokolle}}

{bericht("zeitprotokoll.md", "Zeitprotokoll", "Beginn, Ende und Pausen je Schritt für Ablauf~A und Ablauf~B.")}
{bericht("korrekturprotokoll.md", "Korrekturprotokoll", "Jede Korrektur mit Abschnitt, altem und neuem Text und Anlass.")}
"""


if __name__ == "__main__":
    (ZIEL / "appendix1.tex").write_text(anhang_a(), encoding="utf-8")
    (ZIEL / "appendix2.tex").write_text(anhang_b(), encoding="utf-8")
    print("appendix1.tex und appendix2.tex geschrieben")
