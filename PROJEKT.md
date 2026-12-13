# Mamrelia Steuer-Office

**Projektstand 0.2 · Dokumentationsstand 13. Dezember 2026 · Privates Projekt für einen kleinen Pilates-Betrieb**

Mamrelia soll die Arbeit zwischen einem fotografierten Beleg nach dem Kurs und der jährlichen Steuererklärung so kurz wie möglich machen. Das wichtigste Ergebnis ist eine Zahl, die sich vom Jahresergebnis über die Zahlung bis zum unveränderten Beleg erklären lässt. Perspektivisch soll sich zeigen, wie sich der Betrieb auf die gemeinsame Einkommensteuer des Haushalts auswirkt.

Heute funktioniert eine lokale Buchhaltung für einfache Zahlungen. Eine vollständige steuerliche Gewinnermittlung, die Erklärung gegenüber dem Finanzamt und eine gemeinsame Einkommensteuerprognose stehen noch aus.

**Schnelleinstieg** · [Anwendung starten](README.md) · [Für Agenten](AGENTS.md) · [Aktuelle Übergabe](docs/UEBERGABE.md) · [Nächste Aufgaben](docs/IMPLEMENTATION_PLAN.md)

![Startansicht mit fiktiven Daten](docs/Vorschau-0.2.png)

[Ansicht im Dunkelmodus](docs/Dunkel-0.2.png) · [Schmale Ansicht](docs/Mobil-0.2.png) · [Was seit 0.1 neu ist](docs/VERSION_0.2.md)

## 1. Ausgangspunkt

Die Software wird privat entwickelt und nicht vertrieben. Die erfassten Geschäftsvorgänge gehören zu einer selbständigen Tätigkeit. Deshalb braucht auch das kleine Projekt eine sorgfältige Trennung von privaten und betrieblichen Zahlungen, unveränderte Belege und nachvollziehbare Korrekturen.

Der Nutzer erwartet ungefähr **100 Vorgänge jährlich**, insgesamt deutlich unter 10.000 Einträgen nach seiner ersten Schätzung. Technisch entstehen mehr Datenbankzeilen als Geschäftsvorgänge, etwa durch Teilzahlungen und Protokolle. Das Volumen der Bilder und der vollständigen Sicherungen wird voraussichtlich früher eine Rolle spielen als die Anzahl der Buchungen.

Zwei Personen sollen zusammenarbeiten können. Eine Person erfasst nach dem Kurs möglichst schnell Belege und Einnahmen. Die zweite prüft die Zuordnung, klärt Sonderfälle und bereitet später die Steuererklärung vor. Beide können dieselbe Aufgabe übernehmen, soweit ihre Rechte reichen. Ein späterer Zugang zu Haushaltsdaten soll ausdrücklich vergeben werden.

### Welche Probleme lösen wir?

| Alltagssituation | Gewünschtes Ergebnis | Heute verfügbar |
|---|---|---|
| Unterwegs kommt ein Beleg hinzu | Original sofort sichern und später in Ruhe prüfen | Dateieingang auf dem lokalen Rechner. Mobiler Netzwerkzugriff offen |
| Ein Studio überweist mehrere Kurse zusammen | Abrechnung, tatsächliche Auszahlung und eventuelle Gebühren erklären | Ein Vorgang mit einer oder mehreren Zahlungen. Komplexe Zuordnungen offen |
| Eine Rechnung ist geschrieben, das Honorar kommt später | Offenen Betrag kennen und nur tatsächliche Zahlungen auswerten | Offene Posten und Teilzahlungen. Keine eigene Rechnungsausgabe |
| Eine Ausgabe lief über das Privatkonto | Betriebsausgabe einmal erfassen und zusätzliche Geldbewegung nachvollziehen | Einfache Fälle sind umgesetzt |
| Nach Monaten fällt ein Erfassungsfehler auf | Gezielte Korrektur mit Grund und vorheriger Fassung | Historie, Storno und Neuzuordnung. Kein festgeschriebener Jahresstand |
| Am Jahresende müssen Zahlen übertragen werden | Geprüfte Zuordnung zu den Jahresformularen, jede Summe belegbar | Vorläufige Jahresübersicht und Zahlungs-CSV |
| Ein Gerät wird über mehrere Jahre verwendet | Anlage, Abschreibung und spätere Veräußerung durchgängig verfolgen | Noch offen. Eine gewöhnliche Ausgabe ersetzt die Anlagenbehandlung nicht |
| Der Rechner fällt aus | Daten, Originale, Konten und Historie wiederherstellen | Geprüftes lokales Kopierverfahren. Externes Sicherungsziel individuell einzurichten |
| Lohnt sich eine zulässige steuerliche Alternative? | Quellen, Annahmen und Auswirkungen auf den Haushalt sehen | Zukunftsmodul mit getrennten Rechten und Prüfschritten |

## 2. Wie sich ein vollständiger Vorgang anfühlen soll

Die folgenden Beträge sind erfunden. Sie dienen als gemeinsamer Verständnistest für Produkt, Entwicklung und Prüfung.

1. Das Studio rechnet einen Kurs mit 300 € ab. Die Nutzerin speichert die Gutschrift im Eingang. Es gibt jetzt ein Original und noch keinen Zahlungseingang.
2. Sie legt einen Vorgang mit dem Studio als Partner an. Der offene Betrag beträgt 300 €. Ein späterer Bankimport soll die Zahlung diesem Vorgang zuordnen können.
3. Im Dezember kommen 100 € und im Januar 200 € an. Die laufende Ansicht weist zuerst 200 € Rest aus. Nach der zweiten Zahlung ist der Vorgang bezahlt. Der einfache Jahresbericht berücksichtigt die beiden Teilbeträge in unterschiedlichen Jahren.
4. Eine privat bezahlte Raummiete taucht einmal als Ausgabe auf. Die ergänzende Einlage ist keine zweite Ausgabe. Die konkrete Centrechnung steht in der [Fachlogik](docs/FACHLOGIK.md).
5. Später wird ein Zahlungsdatum berichtigt. Die ursprüngliche Fassung bleibt nachvollziehbar. Künftig soll auch sichtbar sein, welche bereits übertragenen Formularwerte sich ändern.
6. Am Jahresende prüft die Verwaltung offene Punkte. Ein fehlender Lohnzettel betrifft die private Prognose. Für den betrieblichen Abschluss zählen die offenen betrieblichen Sachverhalte.

Die Schritte eins bis vier funktionieren für die beschriebenen manuellen Grundfälle. Der Bankimport, die Folgen einer Korrektur für einen festgeschriebenen Abschluss und die private Steuerprognose sind Vorschläge für den Ausbau.

## 3. Prioritäten für Produkt und Gestaltung

- **Kurzer Weg zur Erfassung.** Ein Original ablegen darf ein abgeschlossener Arbeitsschritt sein. Erst beim Prüfen müssen die weiteren Felder geklärt werden. Vorlagen sparen Eingaben und lösen keine ungeprüften Zahlungen aus.
- **Ruhige Oberfläche.** Die Hauptnavigation verbindet Übersicht, Belege, offene Posten, Jahr, Vorlagen und Einstellungen. Auf kleinen Bildschirmen sind Vorlagen über die Suche erreichbar. Einnahmen, Ausgaben und vorläufiges Ergebnis gehören zusammen. Seltene Fachdetails bleiben aufklappbar.
- **Erklärbare Zustände.** Fehlende Belege, offene Beträge und ungeklärte steuerliche Fragen sind verschiedene Dinge. Hinweise sollen eine konkrete nächste Handlung nennen. Eine Farbe allein genügt nicht.
- **Korrekturen ohne Verlust der Herkunft.** Eine versehentlich falsche Zuordnung darf zurück in den Eingang. Eine echte Erstattung braucht künftig einen eigenen wirtschaftlichen Vorgang.
- **Einfacher Betrieb.** Eine führende Datenhaltung, wenige Abhängigkeiten, keine Cloud-Pflicht. Manuelles Arbeiten soll auch bei ausgeschaltetem OCR-, Such- oder KI-Dienst funktionieren.
- **Teilweise nutzbare Ausbaustufen.** Laufende Buchhaltung, betrieblicher Jahresabschluss, private Prognose und Assistenz bekommen eigene Abnahmekriterien. Der noch fehlende Assistent darf die Erfassung nicht ausbremsen.

## 4. Grenzen und bewusste Abweichungen

Die ursprüngliche [Spec 1.0](docs/SPEC_1.0.md) enthält das gesamte Zielprodukt einschließlich einer Startanweisung für einen damaligen Entwicklungsagenten. Das [Review](MAMRELIA_REVIEW.md) schlug eine kleinere erste Version vor. Der Nutzer bat anschließend um diese erste Version mit den Ergänzungen. Daraus entstand der heutige Stand.

| Frühere Vorstellung | Stand 0.2 | Grund bzw. offene Konsequenz |
|---|---|---|
| Proxmox, PostgreSQL, interne Webanwendung | Windows, SQLite, Zugriff nur vom selben Rechner | Geringer Einrichtungsaufwand. Umzug braucht ein eigenes Betriebskonzept |
| Django mit HTMX | Django-Templates und kleines lokales JavaScript | Die aktuellen Abläufe funktionieren mit gewöhnlichen Formularen. HTMX ist nicht installiert |
| Paperless als bevorzugtes Archiv | Originale als Binärdaten in SQLite | Ein konsistenter Datenstand. Sicherungsgröße und spätere Portabilität beobachten |
| Prüfung von Haben, Paperless und Vault vor Eigenbau | Lokaler Eigenbau bereits vorhanden | Keine abgeschlossene Vergleichsstudie belegt. Bestand anhand derselben Testfälle bewerten |
| Rechnungen als eigener Bereich | Offene Posten | Der heutige Funktionsumfang erlaubt Zahlungsverfolgung. Rechnungsnummern und Ausgabe fehlen |
| Verwaltung und Unternehmerin mit optionalen Haushaltsrechten | Zwei betriebliche Konten, Unterscheidung über `is_staff` | Vor privaten Lohndaten eine eigene Berechtigung und getrennte Exporte einführen |
| Vollständige Jahresformulare und Steuerregeln | Interne Kategorien und aktueller Zahlungsbericht | Der Referenzjahrgang 2026 ist ein Ziel, kein freigegebener Formularkatalog |
| Ein großes Zielrelease | Arbeit in kleinen, getrennt prüfbaren Schritten | Vollständiges Zielbild bleibt als längerfristige Orientierung erhalten |

Der geplante Umfang schließt öffentliche Registrierung, kommerziellen Vertrieb, automatische Steuerabgabe, eine direkte Bankverbindung, Lohnabrechnung, Warenwirtschaft und ein eigenes Kursbuchungssystem aus. Das Projekt ist kein elektronisches Kassensystem. Ein späterer Bedarf an solchen Funktionen würde die fachliche und technische Bewertung verändern.

## 5. Was wir als Nächstes brauchen

**Technisch als Nächstes** brauchen wir nach dem getesteten Versionswechsel von 0002 auf 0003 einen reproduzierbaren Weg für künftige Updates und für den Rückweg auf eine frühere Fassung. Der lokale Test mit zwei Konten ist wiederholbar. Eine Wiederherstellung von einem getrennten Medium und ein echter Gerätewechsel sind noch offen. [Übergabe und Prüfergebnisse](docs/UEBERGABE.md)

**Fachlich entscheidend** ist das tatsächliche Abrechnungsmodell. Wenn die meisten Studios über Gutschriften abrechnen, lohnt sich die Zuordnung von Abrechnung, Gebühren und Auszahlung früher. Wenn überwiegend eigene Rechnungen geschrieben werden, stehen Rechnungsausgabe, Statusprüfung und Nummernvergabe im Vordergrund. Für beide Richtungen brauchen wir vollständig erfundene Beispiele mit realistischen Abläufen.

**Im Betrieb** sind zwei Punkte zu klären. Soll der Rechner die einzige Installation bleiben oder müssen zwei Geräte gleichzeitig zugreifen? Wo liegen eine unabhängige Sicherung und die getrennte Kopie des Schlüssels? Im Projekt werden dazu nur Verfahren und Zuständigkeiten dokumentiert, keine realen Geheimnisse.

## 6. Wegweiser durch die Unterlagen

| Frage | Maßgebliche Unterlage |
|---|---|
| Wie starte ich die Anwendung? | [Bedienung und Schnellstart](README.md) |
| Was soll der nächste Agent zuerst wissen? | [Agentenhinweise](AGENTS.md) und [Übergabe](docs/UEBERGABE.md) |
| Was war die vollständige ursprüngliche Idee? | [Unveränderte Spec 1.0](docs/SPEC_1.0.md) und [Review mit T36–T45](MAMRELIA_REVIEW.md) |
| Welche Entscheidungen sind gefallen und welche Annahmen offen? | [Bestandsaufnahme und Entscheidungen](docs/DISCOVERY.md) |
| Wo ist ein Verhalten implementiert? | [Architektur, Routen und Rechte](docs/ARCHITECTURE.md) |
| Welche Daten bedeuten was? | [Datenmodell, Berechnungen und Beispiele](docs/FACHLOGIK.md) |
| Wie könnte die spätere Steuerlogik aussehen? | [Steuermodule und Quellenstrategie](docs/STEUERMODULE.md) |
| Wie wird sicher entwickelt und getestet? | [Entwicklungsanleitung](docs/ENTWICKLUNG.md) |
| Wie funktionieren Sicherung, Wiederherstellung und Systemwechsel? | [Betrieb und Sicherheit](docs/OPERATIONS.md) |
| Welche Arbeitsabläufe muss der Betrieb selbst festlegen? | [Entwurf der Verfahrensdokumentation](docs/VERFAHRENSDOKUMENTATION.md) |
| Welche Arbeit hat welchen Nutzen und wann ist sie fertig? | [Arbeitsplan mit Abnahmekriterien](docs/IMPLEMENTATION_PLAN.md) |
| Welche Fälle sind bewiesen und wo fehlen Tests? | [Testmatrix T01–T45](docs/TESTMATRIX.md) und [bisheriger Testbericht](docs/TEST_REPORT.md) |

Die Unterlagen sind zum Lesen im Projektordner ausgelegt. Relative Links bleiben beim Verschieben des Quellprojekts zusammen mit den Dateien erhalten. Eine Kopie des Projektordners ersetzt keine Sicherung der Betriebsdaten.
