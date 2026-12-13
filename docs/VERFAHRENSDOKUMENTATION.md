# Arbeitsabläufe des Betriebs · Entwurf zur Ergänzung

[Projektübersicht](../PROJEKT.md) · [Technischer Betrieb](OPERATIONS.md) · [Fachlogik](FACHLOGIK.md) · [Testmatrix](TESTMATRIX.md)

**Version 0.2 · Ausgangsstand 13.12.2026 · Noch nicht durch den Betreiber bestätigt.**

Diese Vorlage beschreibt den vorgeschlagenen Umgang mit der lokalen Anwendung. Sie unterscheidet technische Möglichkeiten und organisatorische Entscheidungen. Tatsächlich gelebte Verfahren, organisatorische Verantwortlichkeiten und Aufbewahrungsregeln müssen vor einer produktiven Freigabe mit dem Betreiber abgeglichen werden. Eine abgeschlossene steuerliche Verfahrensprüfung oder Konformitätszusage liegt nicht vor.

## 1. Geltungsbereich festlegen

Die folgende Tabelle kann in einer geschützten betrieblichen Kopie ausgefüllt werden. Sensible Angaben und reale Kontoinformationen gehören außerhalb des Quellprojekts. Im Projekt genügt die Angabe, welche Verfahren fachlich geklärt wurden.

| Entscheidung | Stand | Wer klärt sie? |
|---|---|---|
| Geltender Betrieb, Tätigkeitsbeginn, Zeitraum und führendes System | Offen | Inhaberin und Verwaltung |
| Wer Belege erfasst, wer korrigiert und wer Monatsprüfungen durchführt | Technische Rollen vorhanden, organisatorisch offen | Betreiber |
| Welche Konten, Barwege und Plattformen tatsächlich genutzt werden | Offen | Inhaberin |
| Welche Unterlagen im Original verbleiben und wo Papierbelege aufbewahrt werden | Offen | Betreiber mit fachlicher Prüfung |
| Ort und Zugriffsschutz der Arbeitsinstallation | Lokale Variante vorhanden, realer Betrieb offen | Technisch Verantwortliche |
| Unabhängige Kopie, Schlüsselverwahrung und Stellvertretung | Offen | Technisch Verantwortliche und Betreiber |
| Prüfrhythmus, zulässige Ausfallzeit und maximaler Datenverlust | Vorschlag täglich sichern, vierteljährlich zurückspielen | Betreiber |
| Softwarestand, Änderungen und Freigabe der eingesetzten Verfahren | 0.2 als Teststand dokumentiert | Verwaltung |

## 2. Belegeingang

**Eingang am Rechner.** Datei aus der zulässigen Quelle auswählen. Bei elektronischen Unterlagen die ursprünglich empfangene Datei erhalten. Beim Fotografieren Vollständigkeit und Lesbarkeit aller Seiten prüfen. Keine unbeteiligten Personen, Gesundheitsangaben oder weiteren Unterlagen mit aufnehmen. Bei fehlender Verbindung den Eingang erst als erledigt betrachten, wenn das Original in der App nachweisbar ist.

**Kontrolle.** Nach der Bestätigung den Eintrag im Belegeingang oder direkt am Vorgang prüfen. Bei gleicher Prüfsumme den bestehenden Beleg und seine Zuordnung ansehen. Bei einem zweiten Foto desselben Dokuments zusätzlich auf gleichen Partner, gleiche Nummer, Datum und Betrag achten. Bei inhaltlichem Widerspruch die Klärung dokumentieren.

**Ausnahmen.** Ein beschädigtes, unvollständiges oder nicht unterstütztes Dokument bleibt in seiner zulässigen ursprünglichen Ablage erhalten, bis ein lesbarer und geeigneter Umgang geklärt ist. Einen PDF-Ausdruck niemals als alleinige Arbeitslösung für einen noch benötigten strukturierten Datensatz betrachten. Version 0.1 führt keinen strukturellen E-Rechnungsabgleich durch. Papiervernichtung ist durch diese Vorlage nicht freigegeben.

## 3. Zuordnung und Erfassung

1. Im Journal nach bestehender Referenz, Partner und Betrag suchen. Fallweise den Eingang mit einer bereits manuell erfassten Ausgabe verknüpfen.
2. Wenn noch kein Vorgang existiert, Art, Belegdatum, Gesamtbetrag, betriebliche Beschreibung und Kategorie erfassen. Optional den einzelnen Leistungstag ergänzen. Partner und Referenz so ergänzen, dass der Vorgang später eindeutig auffindbar ist.
3. Bei gemischter Verwendung den nachvollziehbaren Anteil und seine Herleitung festhalten. Anlagegüter und ungeklärte steuerliche Fälle gesondert markieren und außerhalb der einfachen Vorschau prüfen.
4. Fehlende Unterlagen nachfordern. Ein Nachweistext kann eine bestehende Dokumentation erläutern. Das Ausfüllen eines Textfelds entscheidet keine steuerliche Anerkennung.
5. Bei wiederkehrendem Sachverhalt gegebenenfalls Vorlage aktivieren. Monat, Bezug, Betrag, neue Referenz und Zahlung beim nächsten Auftreten erneut prüfen.

## 4. Zahlungen

Eine tatsächliche Zahlung anhand des passenden Nachweises erfassen. Datum und Weg sind für jeden Teilbetrag einzeln zu prüfen. Bei einer offenen Forderung das spätere Zahlungsziel nicht als Zahlung buchen. Privat beglichene betriebliche Ausgaben und privat vereinnahmte Honorare mit dem richtigen Zahlungsweg erfassen. Die von der Anwendung abgeleiteten Zusatzbewegungen nicht nochmals eingeben.

Bei einer Sammelabrechnung zuerst die Vertragsrolle und Zusammensetzung klären. Derzeit lassen sich mehrere Teilzahlungen für einen Vorgang abbilden. Für eine Auszahlung zu mehreren Vorgängen, abgezogene Gebühren und wirtschaftliche Rückzahlungen fehlt eine umfassende Funktion. Solche Fälle auf einer geschützten offenen Liste außerhalb des Projekts dokumentieren und mit einer unabhängigen Berechnung abgleichen. Eine Differenz niemals durch eine erfundene Zahlung beseitigen.

Barzahlung als eigenes Ereignis mit tatsächlichem Tag und Nachweis erfassen. Die App hat kein vollständiges elektronisches Kassenmodul. Die tatsächlichen Anforderungen des Betriebs an Kassenführung und Nachweise sind separat zu prüfen.

## 5. Korrekturpfade

| Situation | Vorgehen | Erwartete Spur |
|---|---|---|
| Tippfehler im Titel | Verwaltung ändert den Vorgang mit Grund | Revision und Vorfassung erhalten |
| Original am falschen Vorgang | Mit Begründung lösen, erneut zuordnen | Gleiche Originalbytes, neue Zuordnung, Einträge in der Historie |
| Falsches Zahlungsdatum | Fehlerhafte Zahlung begründet stornieren und korrekt neu erfassen | Alte Zeile storniert, neue Zeile aktiv. Beide betroffenen Jahre erneut prüfen |
| Doppelt erfasster Vorgang | Prüfen, ob wirklich ein Duplikat vorliegt. Irrtümliche Zahlungen einzeln berichtigen und danach Vorgang stornieren | Historie beider Datensätze nachvollziehbar |
| Echte Rückzahlung | Ursprünglichen Eingang erhalten und die reale Rückzahlung eigenständig klären | Bis B04 separate Dokumentation des wirtschaftlichen Zusammenhangs |
| Versehentlich privater Upload | Zugriff und notwendige Aufbewahrung klären. Zurückstellen genügt nicht zum Entfernen | Entscheidung dokumentieren. Keine direkte Manipulation der Datenbank |
| Änderung nach Übertragung einer Steuererklärung | Betroffene Jahre und Ausgabefassungen abgleichen, weiteres Vorgehen fachlich klären | In 0.1 ist dafür eine eigenständige geschützte Dokumentation nötig |

## 6. Monatsprüfung

- [ ] Eingang durchgesehen. Nicht zugeordnete und zurückgestellte Belege sind erklärt.
- [ ] Kontobewegungen, Barvorgänge und Abrechnungen gegen vorhandene Zahlungseinträge abgeglichen. In 0.1 erfolgt dieser Abgleich manuell.
- [ ] Fällige Vorlagen geprüft, fehlende Nachweise nachverfolgt und offene Forderungen auf Restbetrag kontrolliert.
- [ ] Privatkonto und betriebliche Anteile plausibel. Keine doppelte Erfassung einer abgeleiteten Einlage oder Entnahme.
- [ ] Besondere Sachverhalte, Auslandsbezüge, Geräte und mögliche Statuswechsel separat dokumentiert.
- [ ] Änderungen an früheren Monaten und betroffene Folgeperioden überprüft.
- [ ] Lokale Rückspielprobe durchgeführt und Bezug zur letzten Sicherung kontrolliert.
- [ ] Sicherung angelegt, unabhängige Kopie und zugehörige Schlüsselgeneration kontrolliert.

Die Monatsansicht berechnet Werte dynamisch. Eine abgehakte Prüfung dieser Vorlage sperrt den Monat technisch nicht. Zeitpunkt, Prüfer, Abweichungen und Wiedervorlage gehören in einen geeigneten betrieblichen Nachweis.

## 7. Jahresprüfung

Den Vollständigkeitsabgleich auf beide Seiten des Jahreswechsels erweitern. Unterlagen zu Anlagen, privaten Anteilen, besonderen Einnahmen und Ausgaben sowie weiteren Tätigkeiten ergänzen. Wechselnde rechtliche Voraussetzungen prüfen. Die Jahres-CSV bildet nur erfasste Zahlungswirkungen ab. Einen unabhängigen, für den konkreten Fall geeigneten Abschlussweg verwenden, solange D01–D06 fehlen.

Ein späterer Abschluss sollte die verwendete Fassung, freigegebene Regeln, Datenstand, Prüfer, Abweichungen und Übertragung getrennt von laufenden Entwürfen aufbewahren. Die private Prognose erhält ein eigenes Verfahren und eigene Rechte. Der betriebliche Export soll ohne Gehalts- und Haushaltsunterlagen auskommen.

## 8. Aufbewahrung, Änderungen und Notfall

Die konkrete Aufbewahrungsdauer nach Dokumentart, Fristbeginn und etwaigen Sperren bestimmen. Die Original-Spec gibt hierfür Prüfansätze. Die laufende Anwendung besitzt keine Fristenverwaltung oder automatische Löschung. Bei der späteren Konzeption Arbeitsdaten, Kopien, Vorschaubilder, Suchindizes, abgeleitete Texte und Exporte gemeinsam betrachten. Ausgangspunkte sind [§ 146 AO](https://www.gesetze-im-internet.de/ao_1977/__146.html) und [§ 147 AO](https://www.gesetze-im-internet.de/ao_1977/__147.html).

Vor Änderungen an Software oder Speicherort die bisherige Fassung und einen geprüften Datenstand erhalten. Nach Umsetzung anhand eines typischen Vorgangs und einer Rückspielprobe kontrollieren, ob sich Darstellung, Beträge oder Zugriff geändert haben. Die [Betriebsanleitung](OPERATIONS.md) beschreibt den Wiederanlauf. Bei Ausfall neue Vorgänge in einer geschützten Zwischenablage sammeln und nach dem Wiederanlauf genau einmal abgleichen.

### Protokollvorlage für die betriebliche Kopie

| Datum und Gültigkeit | Vorgang oder Verfahrensänderung | Verantwortliche Rolle | Nachweis und Ergebnis | Abweichung und Folgemaßnahme |
|---|---|---|---|---|
| offen | Erstfreigabe | offen | offen | offen |
| offen | Wiederherstellungsprobe | offen | offen | offen |
| offen | Software- oder Regeländerung | offen | offen | offen |

Frühere freigegebene Fassungen mit Gültigkeitszeitraum erhalten. Eine Anpassung dieser Projektvorlage ändert bereits verwendete betriebliche Fassungen nicht automatisch.
