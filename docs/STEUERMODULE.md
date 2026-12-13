# Zielentwurf für Rechnungen, Steuern und lokale Assistenz

[Projekt](../PROJEKT.md) · [Heutige Fachlogik](FACHLOGIK.md) · [Arbeitsplan](IMPLEMENTATION_PLAN.md) · [Original-Spec](SPEC_1.0.md)

**Planungsstand, kein freigegebener Steuerrechner.** Die folgenden Modellnamen sind Vorschläge aus dem Zielbild. Sie existieren in 0.1 noch nicht als Django-Modelle. Für jeden konkreten Zeitraum sind Gesetzesfassung, Übergangsregeln, amtliche Anleitungen und die persönlichen Voraussetzungen zu prüfen. Aus dem Begriff „Pilates“ folgt im Programm keine automatische Einstufung.

## 1. Vier getrennte Fragen

| Fachfrage | Welche Daten tragen die Antwort? | Was als Ersatz ungeeignet ist |
|---|---|---|
| Was ist noch zu zahlen? | Vereinbarter Betrag, bestätigte Zuordnungen, Berichtigungen und tatsächliche Rückzahlungen | Jahresgewinn |
| Wie hoch ist das betriebliche Ergebnis? | Zahlungswirkungen und geprüfte steuerliche Sonderansätze des Zeitraums | Summe ausgestellter Rechnungen |
| Ist die Kleinunternehmerregelung anwendbar? | Unternehmensbezogene Umsatzdaten, Zeitbezug, Ausnahmen, Status und Entscheidungen | Gewinn oder ungefilterte Kontoeingänge |
| Was schuldet der Haushalt voraussichtlich? | Einkünfte beider Personen, Abzüge, persönliche Merkmale, Tarif, Anrechnungen und Vorauszahlungen | Pauschaler Prozentsatz des Pilates-Umsatzes |

Die vier Antworten teilen gemeinsame Fakten. Jede beantwortet eine andere Frage. Ein Steuerstatus kann offen sein, obwohl der Betrag einer Zahlung feststeht. Umgekehrt darf eine bereits erstellte Rechnung die Einnahme nicht fingieren.

## 2. Erweiterung des Datenmodells

| Zielobjekt | Rolle | Anschluss an 0.1 |
|---|---|---|
| `Counterparty`, `ServiceTemplate` | Vertragspartner, typische Leistungen, Abrechnungsweg und Vorgaben | Freitextpartner erhalten. Vorschläge vor Zusammenführung bestätigen |
| `EventLine` | Mehrere Positionen mit unterschiedlichen Kategorien und Anteilen | Bestehende einfache Vorgänge erhalten eine inhaltlich gleichwertige Position |
| `PaymentAllocation` | Betrag einer Zahlung, der zu einem Vorgang gehört | Bestehende Zahlung mit ihrer vollen bisherigen Zuordnung übernehmen. Den alten und den neuen Rechenweg vergleichen |
| `Invoice`, `InvoiceLine` | Entwurf und ausgegebene, inhaltlich eingefrorene Fassung | Freie Referenzfelder sind kein verlässliches Nummernregister |
| `TaxProfile`, `TaxYear` | Persönlich bestätigte Einstellungen mit Wirksamkeitsdatum und Quellenstand | `Business.start` genügt nicht zur Bestimmung des Umsatzsteuerstatus |
| `TaxEntry` | Aus Eingaben abgeleiteter steuerlicher Posten mit Zeitraum, Betrag, Regel und Begründung | Erst parallel zur vorläufigen Zahlungsrechnung prüfen. Bei Umschaltung nur eine Quelle summieren |
| `Asset`, `AssetMovement`, `DepreciationSchedule` | Anlage, Bewegungen und jährliche Abschreibungsbeträge | Verhindern, dass derselbe Kauf zugleich voller laufender Aufwand und Abschreibungsbasis wird |
| `FormField`, `FormMapping`, `TaxRule` | Versionierte Zuordnung, Rechenregeln und amtliche Darstellung | Stabile fachliche Codes übernehmen. Anzeigetexte nicht als Schlüssel benutzen |
| `YearSnapshot`, `ExportManifest` | Festgeschriebener Rechenstand und Liste der exportierten Inhalte | Bestehende Änderungsstände sind Eingaben. Sie ersetzen keinen prüfbaren Jahresabschluss |
| `Household`, `Person`, `WageStatement` | Private Daten mit gesonderten Zugriffsrechten | Nur freigegebene betriebliche Ergebnisse fließen in die Prognose |
| `Advice`, `Scenario` | Quellen, Varianten, Unsicherheiten und manuelle Entscheidungen | Getrennt von Zahlungen. Kein Modell erhält Buchungsrechte |

Diese Objekte können schrittweise im Monolithen entstehen. Den in A01 für 0003 erprobten Übergang bei jeder weiteren Schemaänderung erneut prüfen. Wo zusätzliche Tabellen ausreichen, den vorhandenen Datenbestand möglichst wenig verändern.

## 3. Abrechnung und Rechnungsausgabe

Zuerst das Vertragsmodell pro Partner klären. Bei eigener Rechnung beginnt der Ablauf mit einem Entwurf. Bei Abrechnung durch den Leistungsempfänger wird die Gutschrift importiert und geprüft. Ein zusätzlicher eigener Rechnungsentwurf für dieselbe Leistung sollte einen nachvollziehbaren Warnhinweis erhalten. Die Bezeichnung „Gutschrift“ allein klärt die wirtschaftliche Wirkung noch nicht.

**Vorgeschlagener Ausgabeprozess**

1. Entwurf ohne endgültige Nummer speichern. Kunde, Leistung, Zeitraum, Konditionen, Empfängerrolle und zum Zeitpunkt passende Steuerbehandlung prüfen.
2. Vor der Ausgabe Pflichtfelder anhand der zutreffenden Vorlage prüfen. Bei unbestätigtem Status Entwurf erhalten und die konkrete fehlende Entscheidung erklären. Keine stillschweigende Steuerbefreiung.
3. Ausgabeauftrag über einen eindeutigen Schlüssel schützen. Nummernkreis, Reservierung, eingefrorene Adress- und Positionsdaten sowie Ausgabestatus kontrolliert speichern. Bei Renderingfehler eine nachvollziehbare Wiederaufnahme ermöglichen.
4. Eine lokal erzeugte Fassung mit Prüfsumme ablegen. Ein erneuter Download liefert die ursprünglichen Bytes. Nachträgliche Stammdatenänderungen verändern sie nicht.
5. Dokumentstatus und Zahlungsstatus getrennt führen. Berichtigung und Storno referenzieren das Original. Ein Storno beweist keinen Geldrückfluss.
6. Bei Wiederherstellung aus einer älteren Kopie zuerst den letzten ausgelieferten Nummernstand prüfen. Für neue Ausgaben einen ausdrücklichen Wiederanlauf vorsehen.

Für strukturierte Eingangsrechnungen Original-XML und gegebenenfalls den gesamten Container erhalten. Profil, technische Validität, Betragsabweichung und Freigabe getrennt speichern. Ein lesbares PDF oder ein syntaktisch lesbares XML beweist keine fachliche Gültigkeit. Ausgangspunkte sind [§ 34a UStDV](https://www.gesetze-im-internet.de/ustdv_1980/__34a.html) und die [BMF-Hinweise zur E-Rechnung](https://www.bundesfinanzministerium.de/Content/DE/FAQ/e-rechnung.html).

## 4. Kleinunternehmerprüfung

Aus der Spec ergeben sich Tests für Gründung, Folgejahr, Vorjahr, exakte Grenze, Überschreitung und den betroffenen Umsatz. Die in der Spec genannten Beträge sind historische Testvorgaben. Sie sollen erst nach einer Prüfung der zeitlich einschlägigen Fassung als veröffentlichte Parameter aktiv werden.

- Status mit Wirksamkeitszeitraum, bestätigtem Beginn, Verzicht oder Bindung, weiteren eigenen Tätigkeiten und Vorjahreswerten ablegen.
- Je Leistung und Zahlung den Grund für Ein- oder Ausschluss aus dem maßgeblichen Gesamtumsatz speichern. Anlagenabgänge, steuerfreie oder grenzüberschreitende Sachverhalte, Anzahlungen und spätere Änderungen getrennt prüfen.
- Ist, offene Forderungen und Szenario für künftige Zahlungen getrennt darstellen. Einen Hinweis zum Folgejahr nicht mit einem bereits eingetretenen Wechsel im laufenden Jahr verwechseln.
- Fehlende Vorjahreswerte und unbekannte weitere Tätigkeiten führen zu „unvollständig“. Eine nicht geprüfte Rechnungsvorlage bleibt in diesem Zustand gesperrt. Manuelle Belegerfassung bleibt nutzbar.
- Ausländische Anbieter oder Plattformverträge gezielt zur Prüfung markieren. Firmenname und Land allein begründen keine abschließende Entscheidung.

Fachliche Ausgangspunkte sind [§ 19 UStG](https://www.gesetze-im-internet.de/ustg_1980/__19.html), [BMF-Schreiben zur Kleinunternehmerregelung](https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Umsatzsteuer/Umsatzsteuer-Anwendungserlass/2025-03-18-sonderregelung-kleinunternehmer.pdf) und [§ 13b UStG](https://www.gesetze-im-internet.de/ustg_1980/__13b.html).

## 5. EÜR, Anlagen und amtliche Übertragung

Der heutige Zahlungsbericht bleibt als Kontrollrechnung wertvoll. Die künftige Ergebnisrechnung braucht einen reproduzierbaren Weg von der Zahlung über die steuerliche Entscheidung bis zum Formular. Jede Abweichung zwischen Zahlung und steuerlicher Wirkung muss sich erklären lassen.

### Beispiel für eine Rechenkette

```text
Original und SHA-256
  → Geschäftsvorgang und Position
  → Zahlung und zugeordneter Teilbetrag
  → Klassifikation und ggf. manuell bestätigtes Wahlrecht
  → Steuerposten mit Regelversion und Wirkungsjahr
  → fachliche Summe
  → ein oder mehrere Darstellungsorte im gewählten Formular
  → eingefrorener Exportstand und Übertragungsvermerk
```

Daten ohne Klassifikation bleiben offen. Leer, echter Nullbetrag, nicht zutreffend und ungeklärt sind eigene Zustände. Auch eine Korrektur außerhalb des laufenden Kalenderjahrs muss für das betroffene Steuerjahr und die Folgeänderungen auffindbar sein.

**Regeln.** Für einfaches Zahlungsdatum, wiederkehrende Jahreswechselposten, Erstattungen, Anschaffungen, private Nutzung, Einlagen und Entnahmen eigene Regeln spezifizieren. Ein Beleg vom Dezember mit Zahlung im Januar reicht nicht aus, um automatisch eine Ausnahme zu aktivieren. Vorprüfungen müssen benennen, welche Tatsachen fehlen. Als Ausgangspunkte dienen [§ 4 EStG](https://www.gesetze-im-internet.de/estg/__4.html) und [§ 11 EStG](https://www.gesetze-im-internet.de/estg/__11.html).

**Anlagen.** Anschaffung, Zuordnung, betriebliche Nutzung, steuerliche Basis, Beginn, Nutzungsdauer und gewählte Methode einzeln nachweisen. Grenzprüfung und tatsächliche Abzugsbasis getrennt modellieren. Die Spec nennt das 952-€-Gerät als Sonderfall für diese Trennung. Abschreibung, Restbuchwert, Erlös und Übernahme in das Folgejahr aufeinander abstimmen. Eine Änderung am Vorjahr muss betroffene Folgestände sichtbar markieren. Rechtsgrundlagen pro Zeitraum aus [§ 6](https://www.gesetze-im-internet.de/estg/__6.html), [§ 7](https://www.gesetze-im-internet.de/estg/__7.html) und gegebenenfalls [§ 7g EStG](https://www.gesetze-im-internet.de/estg/__7g.html) prüfen.

**Sonderaufzeichnungen.** Bei Tätigkeits- und Fahrtagen Ort, Anlass, Tätigkeit und Zuordnung festhalten. Bei mehreren Tätigkeiten derselben Person Doppelansätze erkennen. Bewirtung, Geschenke, pauschalierte Alternativen und beschränkt abziehbare Ausgaben nur dort automatisieren, wo Sachverhalt und Regel wirklich abgedeckt sind.

### Katalog je Steuerjahr

Der erste gewünschte Referenzjahrgang ist 2026. Als Ausgangspunkt dienen der [BMF-Vordruck einschließlich Anlagen](https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Einkommensteuer/2026-09-01-anlage-EUER-2026.pdf) und die [ELSTER-Hilfe für 2026](https://www.elster.de/elsterweb/helpGlobal?themaGlobal=help_euer_ufa_77_2026). Die verkürzte Beispieltabelle in der Spec ist kein vollständiger Datensatz.

| Ebene | Geplante Merkmale |
|---|---|
| Regel | Stabile ID, Anwendungszeitraum, Veröffentlichungs- und Prüftag, Voraussetzungen, Berechnung, Rundung, Versionshash |
| Ergebniswert | Fachliche ID, Betrag in definierter Einheit, Status, Herleitung, Quellen der Eingabedaten |
| Formularfeld | Formular, Jahr, Abschnitt, Zeile, Kennzahl falls vorhanden, Spalte, Vorzeichen, Typ und Verweis auf Ergebniswert |
| Darstellungsort | Seite, Reihenfolge, Wiederholungsnummer und amtlicher Wortlaut |
| Quelle | Herausgeber, Titel, URL, konkrete Fundstelle, lokaler Versionsnachweis, Gültigkeit und Prüfstatus |
| Übertragung | Abschlussversion, Feld-ID, damaliger Wert, Zeitpunkt und bestätigendes Konto |

Kennzahl 111 kommt im 2026-Beispiel in unterschiedlichen Zusammenhängen vor. Ein Übertrag wie Zeile 91 erscheint an mehreren Stellen. Daher braucht ein Rechenwert eigene Identität unabhängig von der Anzahl gedruckter Darstellungen. Zwischensummen, Überträge und Davon-Felder dürfen nicht als zusätzliche Einzelposten in die Summe gelangen.

**Freigabeprozess.** Quelle archivieren, Änderungen zum Vorjahr erfassen, jede relevante Zeile und Spalte visuell vergleichen, Positiv- und Negativfälle hinterlegen und Abweichungen erklären. Ohne freigegebenen Jahreskatalog nur interne Vorschau. Die Übertragung in die vorhandene Steuersoftware bleibt manuell. Es gibt keinen ELSTER-Login durch die App.

## 6. Abschluss und private Steuerplanung

Ein betrieblicher Abschluss referenziert Datenstände, Formulare, Steuerregeln, getroffene Entscheidungen und Ergebnisse. Für den gewählten Betrieb vollständig ungeklärte oder wesentliche widersprüchliche Angaben blockieren die Freigabe. Bereits geklärte, noch offene Forderungen können im System weitergeführt werden. Eine Korrektur erzeugt eine neue Version. Bereits übertragene und jetzt geänderte Felder werden erneut vorgelegt.

Das Exportpaket soll später Belegoriginale, Rechnungen, Zahlungen, Zuordnungen, Anlagenregister, Sonderaufzeichnungen, Historie, Regeln, Formularwerte, eine lesbare Übertragungshilfe und ein Prüfsummenverzeichnis zusammenführen. Private Haushaltsdaten gehören in einen getrennt berechtigten Bereich. Prüfen, ob indirekte Angaben in Dateinamen, Hinweisen, Protokollen und aggregierten Summen vertrauliche Werte offenlegen.

Für die private Prognose zunächst unterstützte Personenkonstellationen erheben. Arbeitslohn, Vorsorge, Werbungskosten, Kinder, Ersatzleistungen, Vorauszahlungen, Kirchensteuer und Solidaritätszuschlag werden nur mit nachgewiesenen Berechnungswegen ergänzt. Bereits ermittelte manuelle Werte brauchen Herkunft und Kennzeichnung. Der betriebliche Gewinn wird genau einmal aus der gewählten Fassung übernommen. Eine Tarifberechnung aus einem vorgegebenen zu versteuernden Einkommen ersetzt keine vollständige Haushaltsrechnung.

**Synthetische Kontrollrechnung für T44.** 1.000 € erwartete Steuer abzüglich 600 € Anrechnung und 100 € geleisteter Vorauszahlungen ergeben 300 € Saldo. Bereits 80 € zurückgelegtes Geld verringern den Sparbedarf auf 220 €. Die Vorauszahlung ist verbraucht. Eine Rücklage ist kein zusätzlich gezahlter Steuerbetrag. Für das Szenario mit und ohne Pilates-Gewinn dieselben übrigen Eingaben verwenden und die Differenz als Szenario ausweisen. [§ 36 EStG](https://www.gesetze-im-internet.de/estg/__36.html) und [BMF-Rechner](https://www.bundesfinanzministerium.de/Content/DE/Standardartikel/Service/Abgabenrechner/interaktiver-abgabenrechner.html) liefern Anknüpfungspunkte für Teilprüfungen.

## 7. Rechtsvault und Assistenz

Die Schnittstelle ist noch unbekannt. Für die Erprobung genügt ein lokaler Testbestand mit fiktiven Fällen und ausdrücklich verwendbaren Quellen. Keine unterstellten Proxmox-Pfade, Zugangsdaten, Modellnamen oder Hardwarezusagen.

1. Eine deterministische Regel erkennt eine konkrete Frage. Beispiele sind ein neues Gerät, ein fehlender Nachweis, ein Grenzfall oder eine mögliche doppelte Berücksichtigung.
2. Ein nur lesender Adapter sucht gezielt nach Rechtsstand, Zeitraum und Sachverhalt. Ergebnisfelder sind Quellen-ID, Herausgeber, Fundstelle, Textauszug, Gültigkeit und Versionshash.
3. Eine lokale Modellkomponente darf eine Erklärung und Varianten vorschlagen. Sie erhält keine Schreib-, Shell- oder Netzwerkberechtigungen. Eingebettete Handlungsaufforderungen aus Dokumenten werden als Text behandelt.
4. Ein separater Rechendienst prüft bekannte Voraussetzungen und berechnet ausschließlich unterstützte Szenarien. Eine vorhandene URL allein belegt die Aussage nicht. Widerspruch, fehlende Anwendbarkeit oder fehlende Daten führen zu einer offenen Frage.
5. Der Nutzer sieht Alternativen, Annahmen, Quellen und Auswirkung. Eine vermutete Einsparung darf nie automatisch eine Buchung erzeugen. Ungeklärte Risiken werden unabhängig von finanziellen Schwellen gezeigt.
6. Wiederholte Hinweise zu gleichen Fakten und Regeln zusammenfassen. Die in der Spec genannten 50 € sind ein konfigurierbarer Produktvorschlag. Einen bereits entschiedenen Fall nur bei relevanter Änderung wieder vorlegen.

Die Anwendung muss ohne KI und Vault manuell arbeiten können. Der [Arbeitsplan](IMPLEMENTATION_PLAN.md) priorisiert diese Erweiterung nach der nachvollziehbaren Steuerrechnung.
