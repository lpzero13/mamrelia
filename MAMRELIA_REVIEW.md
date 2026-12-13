# Mamrelia Steuer-Office · Review der Spec 1.0

13. Dezember 2026 · Vorschläge für die nächste Fassung · Alle Beträge in den Beispielen sind fiktiv.

**Meine Empfehlung ist ein eigenständig nutzbarer Buchhaltungskern.** Für etwa 100 Vorgänge im Jahr zählt, wie schnell ihr nach einem Kurs einen Beleg sammeln und später jeden Euro erklären könnt. Der stärkste Teil der Spec ist die Trennung von Beleg, Vorgang, Zahlung, Rechnung und steuerlicher Wirkung. Die würde ich auch in einer sehr kleinen Anwendung erhalten.

## 1. Was zuerst fertig sein sollte · Abschnitte 0, 14, 15 und 20

| Etappe | Was ihr damit erledigen könnt | Woran ihr merkt, dass es funktioniert |
|---|---|---|
| Erster Probelauf | Einen kleinen Monat mit Testdaten erfassen, prüfen und korrigieren. | Vom vorläufigen Gewinn kommt ihr bis zum Original zurück. Auf einem leeren Testsystem lässt sich derselbe Stand wiederherstellen. |
| Laufende Buchhaltung | Originale einschließlich XML sichern, Einnahmen und Ausgaben erfassen, Rechnungen oder Studiogutschriften zuordnen, Zahlungen und offene Beträge verfolgen. Kleinunternehmerstatus vor der Rechnungsausgabe prüfen. | Eure tatsächlichen Standardfälle funktionieren auch ohne OCR, Vault und Haushaltsdaten. Rechte, Korrekturhistorie, Sicherung und Verfahrensdokumentation sind geprüft. Ungeklärte Fälle bleiben sichtbar. |
| Betrieblicher Jahresabschluss | EÜR, AVEÜR, Anlagen, Sonderaufzeichnungen, Übertragungshilfe und Folgejahr prüfen und exportieren. | Alle relevanten Steuerfälle und der Formularkatalog des Jahres sind geprüft. Frühere Fassungen bleiben reproduzierbar. |
| Erweiterungen | Private Steuerplanung, Szenarien und später quellenbasierte Hinweise. CSV-Import und OCR nach Zeitgewinn im Probelauf. | Jede Erweiterung hat eigene Tests und eine eigene Freigabe. |

**Änderung für Abschnitt 14.** Der betriebliche Abschluss, die private Prognose und der Hinweisassistent erhalten getrennte Freigaben. Fehlende Lohndaten beeinträchtigen die Prognose. Einen betrieblichen Abschluss blockieren nur offene Fragen, die das betriebliche Ergebnis oder seine notwendigen Angaben betreffen. Eine geklärte, noch unbezahlte Forderung darf ins Folgejahr wandern. Ein fehlender Zahlungsnachweis mit unklarem Zahlungseingang bleibt dagegen ein Prüfpunkt. Grundlage für den gewöhnlichen Zahlungsfall ist [§ 11 EStG](https://www.gesetze-im-internet.de/estg/__11.html).

**Auftrag für die erste Erprobung.** Vergleicht vorhandene Lösungen anhand desselben kleinen Testmonats. Prüft zuerst Stammdaten, Zahlung, Korrektur, vollständigen Export und Wiederherstellung. Untersucht den Steuerrechtsvault erst, wenn der Assistent ansteht. So bleibt der Aufwand überschaubar, ohne das langfristige Ziel zu streichen.

## 2. Rechner oder Proxmox · Abschnitte 3 und 4

**Eine Installation führt die Daten.** Wenn ihr beide auch per Handy zugreifen möchtet, würde ich Django mit Templates und HTMX in einer kleinen Debian-VM auf Proxmox betreiben. Der Rechner und die Handys öffnen dieselbe Anwendung per internem HTTPS, unterwegs per VPN. Keine zweite lokale Arbeitskopie mit späterem Abgleich.

| Betriebsart | Meine Wahl | Konsequenz für die Spec |
|---|---|---|
| Ein Rechner, selten gleichzeitige Eingaben, möglichst wenig Pflege | SQLite auf der lokalen Platte | Gebuchte Geldbeträge in ganzen Cent, präzise Zwischenrechnungen in Python mit Decimal. Kurze Schreibvorgänge, eindeutige Schlüssel und Konfliktprüfung. Keine aktive Datenbank im Netzlaufwerk oder Sync-Ordner. |
| Proxmox mit den geplanten zwei Konten, Rechnungsausgabe und getrennten Datenbankrechten | PostgreSQL | Die Anwendung erhält eine eigene Rolle ohne Tabellenbesitz. Sie darf Historie und festgeschriebene Originale lesen und ergänzen, aber weder ändern noch löschen oder leeren. Schemaänderungen laufen mit separaten Rechten. |

Für die beschriebene Proxmox-Variante würde ich **PostgreSQL behalten**. Ausschlaggebend sind Rechte und gleichzeitige Änderungen. Für die Datenmenge genügt auch SQLite. Django unterstützt dort keine echte Dezimalarithmetik in der Datenbank und keine Zeilensperre über `select_for_update()`. Nur die gewählte Variante pflegen. [Django zu SQLite](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes) · [SQLite zur Einsatzwahl](https://www.sqlite.org/whentouse.html) · [PostgreSQL zu Rollen und Rechten](https://www.postgresql.org/docs/current/ddl-priv.html)

**Belege einfach halten.** Falls noch kein gut gesichertes Archiv existiert, würde ich bei PostgreSQL die unveränderten Originale und ausgestellten PDFs in einer eigenen Tabelle als Binärdaten ablegen. Dann gehören Verknüpfungen, Dateien und Historie zum selben Datenbankstand. Dateigrößen begrenzen, Vorschaubilder getrennt halten und einen lesbaren Dateiexport anbieten. Bei 100 Dateien à 2 MB wären es rund 200 MB Rohdaten im Jahr. Ein vorhandenes Paperless kann stattdessen das führende Archiv sein, wenn Originalabruf, Rechte und gemeinsame Wiederherstellung getestet sind. Zusätzliche Dienste wie Redis, Celery und ein lokales Sprachmodell brauchen für den Start keinen Platz im Betrieb. [PostgreSQL zu Binärdaten](https://www.postgresql.org/docs/current/datatype-binary.html) und [konsistenten Sicherungen](https://www.postgresql.org/docs/current/backup-dump.html)

## 3. Fachliche Ergänzungen, die ich vorziehen würde

### Privatkonto als eigener Fall · Abschnitte 4, 5 und 8

Bei der Einrichtung klären, ob es ein eigenes betriebliches Konto gibt. Kontonutzung mit Gültigkeitsdatum führen. Das Zahlungsformular übernimmt den üblichen Zahlungsweg, lässt aber eine abweichende Zahlung zu. Bei einem gemischten Konto nur die ausgewählten betrieblichen Umsätze importieren. Private Kontobewegungen aus Vorschau, Protokoll und Export heraushalten.

Ohne gesondertes betriebliches Konto sind gemäß [ELSTER-Anleitung 2026 zu Zeilen 107 und 108](https://www.elster.de/elsterweb/helpGlobal?themaGlobal=help_euer_ufa_77_2026) die Betriebseinnahmen zugleich als Entnahmen und die Betriebsausgaben als Einlagen zu berücksichtigen. Beispiel für zwei einfache Geldbewegungen ohne weitere Besonderheiten, jeweils vollständig betrieblich und bezahlt.

| Vorgang auf dem Privatkonto | Gewinnwirkung | Entnahme, Z. 107 | Einlage, Z. 108 |
|---|---:|---:|---:|
| Kurshonorar | +300 € | 300 € | – |
| Raummiete | −120 € | – | 120 € |
| Ergebnis | **+180 €** | **300 €** | **120 €** |

Die App leitet die Zusatzangaben genau einmal aus dem bestätigten Vorgang ab. Keine zweite Bankbewegung erzeugen. Einen Kontowechsel im Jahr und nicht zahlungswirksame Sonderfälle gesondert beurteilen.

### Studio, Plattform und Rechnung · Abschnitte 5, 7 und 10

- Je Studio die übliche Abrechnung hinterlegen. Bei „Studio erstellt Gutschrift“ führt die erste Aktion zur Abrechnung. Eine zusätzliche eigene Rechnung für dieselbe Leistung löst eine Rückfrage aus.
- Bei einer Abrechnung können z. B. 300 € Honorar und 15 € Gebühr eine Auszahlung von 285 € erklären. Die Aufteilung erst nach bestätigtem Vertragsmodell anwenden. Ein passender Bankumsatz gleicht die Auszahlung aus.
- Dokumentstatus und Zahlungsstand trennen. Auch eine stornierte Rechnung kann noch eine offene Rückzahlung haben. Den Zahlungsstand aus den zugeordneten Beträgen bilden.
- Vorjahresumsatz und weitere eigene Tätigkeiten der Unternehmerin getrennt vom Pilates-Gewinn erfassen. Den Beginn eines weiteren Angebots nicht automatisch als umsatzsteuerliche Neugründung behandeln. [§ 19 UStG](https://www.gesetze-im-internet.de/ustg_1980/__19.html) · [BMF zur Kleinunternehmerregelung](https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Umsatzsteuer/Umsatzsteuer-Anwendungserlass/2025-03-18-sonderregelung-kleinunternehmer.pdf)

### Formulare und Korrekturen · Abschnitte 6 und 11

Die Stichproben für Raummiete (40/150) und Tagespauschale (67/163) stimmen für 2026. **Ein Rechenwert kann mehrere Stellen im Formular haben.** So steht Zeile 91 unten auf Formularseite 3 und oben auf Seite 4. Das betrifft auch Zeile 28 und 62. Pro Katalogversion einen fachlichen Wert speichern und alle Darstellungsorte mit Seite und Reihenfolge darauf verweisen lassen. So kann auch eine Zeile ohne Kennzahl mehrfach erscheinen. [BMF-Vordruck 2026, PDF-Seiten 3–6](https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Einkommensteuer/2026-09-01-anlage-EUER-2026.pdf)

„Übertragen“ an **Jahr, Abschlussversion, Feld und Wert** binden. Bei einer Korrektur die alte Übertragungsliste erhalten und geänderte Felder einschließlich abhängiger Summen in der neuen Fassung markieren. Eine bereits eingereichte Fassung bleibt separat sichtbar. [§ 146 Abs. 4 AO](https://www.gesetze-im-internet.de/ao_1977/__146.html)

### Zwei kleine Änderungen mit großer Wirkung · Abschnitte 12 und 13

- Den Hinweis zur möglichen Rentenversicherungspflicht selbständig Lehrender beim Anlegen der Tätigkeit zeigen. Falls die Voraussetzungen greifen, ist eine Meldung innerhalb von drei Monaten ab Aufnahme relevant. Status „offen / in Klärung / geklärt“ mit Wiedervorlage genügt. Die Bezeichnung Pilates allein entscheidet die Einordnung nicht. [§ 2 SGB VI](https://www.gesetze-im-internet.de/sgb_6/__2.html) und [§ 190a SGB VI](https://www.gesetze-im-internet.de/sgb_6/__190a.html)
- Die Formulierung zur Steuerreserve in 13.3 präzisieren. Im Saldo aus 13.2 stecken die Vorauszahlungen bereits. Bei 1.000 € erwarteter Steuer, 600 € Anrechnung und 100 € Vorauszahlungen bleiben 300 €. Liegen bereits 80 € auf einem Rücklagenkonto, fehlen ohne Puffer 220 €. Nur die tatsächliche Rücklage mindert hier noch den Sparbedarf. [§ 36 EStG](https://www.gesetze-im-internet.de/estg/__36.html)

## 4. Datensicherheit mit überprüfbaren Ergebnissen · Abschnitt 14

1. **Zugang begrenzen.** Zwei persönliche Konten, interne HTTPS-Verbindung, keine öffentlich erreichbare Datenbank. Die Berechtigung für Haushaltsdaten auch beim direkten Abruf von Dateien, Suche und Export prüfen. Im betrieblichen Bereich keine Rückschlüsse auf private Gehälter über Summen oder Hinweise zulassen. [Django-Checkliste](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
2. **Verlust eines Geräts einplanen.** Datenträger und Sicherungen verschlüsseln, Wiederherstellungsschlüssel getrennt aufbewahren. Belegfotos können durch die automatische Fotosicherung des Handys außerhalb des Heimnetzes landen. Aufnahmeweg am tatsächlichen Gerät prüfen. [OWASP zu Verschlüsselung und Schlüsselverwaltung](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
3. **Ausfall des gesamten Servers testen.** Täglich verschlüsselt auf ein anderes Gerät sichern. Zusätzlich eine regelmäßig getrennte oder gegen Überschreiben geschützte Kopie führen. Bei SQLite die [Backup-API](https://www.sqlite.org/backup.html) verwenden. Externe Belegdateien, Konfiguration, Rollen und Regelversionen einbeziehen. Warnung bei mehr als 24 Stunden ohne erfolgreiche Sicherung. Vierteljährlich eine leere Testumgebung wiederherstellen und Beleganzahl, Prüfsummen, Rechnungsstand und Jahreswerte vergleichen. [BSI zu Offline-Backups und Wiederherstellung](https://www.bsi.bund.de/SharedDocs/Downloads/DE/BSI/Publikationen/Lageberichte/Lagebericht2020.pdf?__blob=publicationFile&v=2#page=12)
4. **Rechnungen nach einem Ausfall schützen.** Ein Backup von gestern kennt die heute versendete Rechnung noch nicht. Ausgegebene Fassungen zeitnah zusätzlich getrennt sichern. Nach dem Zurückspielen zuerst mit den ausgelieferten Rechnungen abgleichen und die nächste Nummer bestätigen. Bis dahin bleibt die Neuausgabe gesperrt.

## 5. Bedienung im Alltag · Abschnitt 2

Vier Ziele genügen zunächst. **Übersicht** zeigt vorläufigen Gewinn, Einnahmen, Ausgaben und konkrete Aufgaben. **Belege** bündelt Eingang, Zahlungen und Buchungen. **Rechnungen** zeigt auf einen Blick, was noch aussteht. **Jahr** enthält Anlagen, Kleinunternehmerprüfung, EÜR und Übertragung. Einstellungen und private Steuerplanung liegen außerhalb der täglichen Navigation.

Am Handy darf „Beleg erfassen“ direkt im Eingang enden. Erst den erfolgreichen Eingang des Originals bestätigen, die Prüfung kann warten. Am Rechner Beleg und Vorschlag nebeneinander anzeigen. Bei einem fehlenden Datum steht dort „Wann bezahlt?“ mit der Option „Noch offen“. Die Monatsprüfung zeigt fehlende Informationen mit nächster Aktion. Bei leerer Liste reicht „Alles geprüft“. Steuerkennzahlen und Berechnungswege öffnen sich bei Bedarf.

## 6. Ergänzungen für den Testkatalog · Abschnitt 16

| ID | Test | Erwartetes Ergebnis |
|---|---|---|
| T36 | Privatkonto wie im Beispiel oben, Abgleich zweimal ausgeführt | Gewinn 180 €, Entnahmen 300 €, Einlagen 120 €. |
| T37 | Zwei echte, gleich hohe Kurszahlungen am selben Tag ohne eindeutige Bank-ID, CSV erneut eingelesen | Beide Zahlungen bleiben erhalten. Unklare Treffer werden zur Entscheidung vorgelegt. |
| T38 | Ausgabe derselben Rechnung aus zwei Browserfenstern, ein Versuch wiederholt sich nach Verbindungsabbruch | Genau eine Nummer und eine abrufbare Originalfassung. |
| T39 | Sicherung von gestern wiederhergestellt, neuere Rechnung bereits beim Kunden | Keine erneute Vergabe ihrer Nummer. Abgleich vor neuer Ausgabe. |
| T40 | Zeile 91 auf zwei Seiten, danach Korrektur der Miete | Identischer Übertrag, einmalige Gewinnwirkung, geänderte Übertragungsfelder erneut offen. |
| T41 | Lohndaten fehlen, betriebliche Angaben vollständig, eine dokumentiert unbezahlte Rechnung | Prognose unvollständig, betrieblicher Abschluss möglich, Forderung weiter offen. |
| T42 | Nutzer ohne Haushaltsrechte öffnet eine direkte Datei-Adresse und exportiert das Betriebsjahr | Kein Zugriff auf private Daten, auch nicht über Dateinamen oder Historie. |
| T43 | PDF und eingebettete XML nennen unterschiedliche Beträge | Original vollständig gespeichert, Abweichung sichtbar, keine ungeprüfte Übernahme. |
| T44 | Steuerreserve mit den Beträgen aus Abschnitt 3 dieses Reviews | Saldo 300 €, noch anzusparen 220 €. |
| T45 | Ein Beleg fehlt in der zurückgespielten Sicherung oder sein Inhalt weicht ab | Wiederherstellung schlägt sichtbar fehl und benennt die betroffene Referenz. |

Die Vorschläge betreffen das Soll-Konzept. Die Tests sind noch keine ausgeführten Abnahmen. Die Rechtsquellen wurden punktuell für die genannten Fälle geprüft. Eine Prüfung eurer persönlichen Einstufung oder des gesamten Formularkatalogs steht aus.
