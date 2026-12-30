# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [1.4.1] - 2026-12-30

### Fixed

- **DKV wies alle Abfragen mit HTTP 403 ab.** Der Schutzdienst vor DKV lehnt
  seit dem 30.12.2026 die Standard-Kennung der Python-Bibliothek
  (`python-requests`) ab. Die Integration sendet jetzt bei jeder Anfrage eine
  eigene Kennung (`DKV-At-Home-HomeAssistant`). Eine neue Anmeldung ist nicht
  nötig.

## [1.4.0] - 2026-11-24

### Added

- **Diagnose-Sensor „Verbindung zu DKV“** (`binary_sensor`, Klasse
  „Verbindung“, Diagnose). „An“, solange die letzte Abfrage geklappt hat. Er
  wird nie „nicht verfügbar“. Attribute `last_success` und `last_error` (nur
  die Art: `blocked`, `auth`, `transient`, `api`, `unexpected`).
- **Reparatur-Hinweis in Home Assistant**, wenn die Abweisung durch den
  Schutzdienst vor DKV (HTTP 403) alle drei Stufen der verlangsamten Abfrage
  überdauert („DKV weist die Anfragen ab“). Er verschwindet von selbst, sobald
  eine Abfrage wieder klappt.
- **README**: Hinweis, den DKV-Verbrauch nicht zusätzlich zu evcc ins
  Energie-Dashboard einzutragen (doppelt gezählt).

- **Blaupause: wartet auf einen verfügbaren DKV-Schalter.** Neue Eingabe
  „Wartezeit, wenn der DKV-Schalter nicht verfügbar ist“ (Voreinstellung 4200
  Sekunden, länger als die längste Pause der Integration nach einer
  Abweisung). Vor jedem Versuch wird gewartet, bis der Schalter wieder da ist,
  und diese Zeit zählt nicht als Versuch. Vorher waren bei einer Abweisung
  nach rund 20 Minuten alle zehn Versuche verbraucht, ohne dass einer DKV
  erreicht hätte. Danach laufen die Aktionen „wenn es nicht klappt“.
- **Blaupause: Variable `dkv_failure_reason`** in den Aktionen „wenn es nicht
  klappt“ (`blocked`, `unavailable`, `not_confirmed`) und die optionale
  Eingabe „Diagnose-Sensor ‚Verbindung zu DKV‘“, damit sich die Meldung nach
  dem Grund richten kann. Ein Start bei Home Assistant-Start gibt es bewusst
  nicht (er könnte nach einem Neustart eine neue Session öffnen).

### Fixed

- **Anmeldung scheitert nicht mehr an der Abfrage der Kontonummer.** Die
  Kontonummer wird zuerst aus dem Zugriffstoken gelesen, ohne Anfrage. Nur wenn
  sie dort fehlt, fragt die Integration `/userinfo`. Bei einer erneuten
  Anmeldung für ein bestehendes Konto gilt zusätzlich: Weist DKV genau diese
  Abfrage ab, bleibt die gespeicherte Kontonummer.
- **Abweisung durch den Schutzdienst vor DKV (HTTP 403, „Access Denied“) wird
  erkannt.** Statt einer Seite voller HTML steht im Log ein Satz mit der
  Referenznummer des Schutzdienstes, und der Dialog zeigt eine eigene
  Fehlermeldung („DKV weist die Anfrage ab“) mit einem neuen Anmeldelink. Eine
  Abweisung gilt nicht als abgelaufene Anmeldung und löst keine erneute
  Anmeldung aus.
- **Kein Dauerfeuer bei einer Abweisung.** Nach einem 403 fragt die
  Statusabfrage nur noch nach 5, 15 und dann alle 60 Minuten statt alle 30
  Sekunden, weil weiteres Anfragen eine Sperre verlängern kann. Die Stufe wird
  gespeichert und überlebt einen Neustart von Home Assistant. Der normale
  30-Sekunden-Takt kommt erst nach zwei gelungenen Abfragen in Folge zurück.
- **Eine Abweisung beim Start** (erster Abruf) beendet die Einrichtung nicht
  mehr mit „wird wiederholt“. Die Integration wird eingerichtet, die Entitäten
  sind „nicht verfügbar“, und der Hinweis in den Reparaturen erscheint.
- **Jeder 403 bei der Statusabfrage gilt als Sperre**, auch einer ohne die
  Sperrseite des Schutzdienstes (leere oder geänderte Antwort). Die Integration
  wartet und fragt langsam weiter, statt eine erneute Anmeldung zu verlangen:
  Die würde die Abfragen ganz anhalten, bis jemand sie durchführt, und läuft
  selbst gegen denselben Schutzdienst.
- Der gespeicherte Sperrzustand wird gegen Uhrsprünge begrenzt (nie länger als
  die größte Stufe) und gilt bei unlesbarem Inhalt als „vorsichtig starten“
  statt als „nicht gesperrt“.
- **Erneute Anmeldung nur für dasselbe Konto.** Meldet man sich mit einem
  anderen DKV-Konto an, bricht der Dialog mit „Anderes DKV-Konto“ ab, die
  bestehende Einrichtung bleibt unverändert.
- **Der Schalter löst beim Anlegen keine eigene zusätzliche Abfrage mehr aus**
  (sie umging das Warten nach einem Neustart).
- Der Diagnose-Sensor zeigt auch bei einer kurzen Störung bei DKV „aus“ mit
  dem Grund, `last_success` ist nur gesetzt, solange er „aus“ ist (kein
  Schreiben in die Datenbank bei jeder Abfrage). Das Gerät aller Entitäten wird
  an einer Stelle definiert.

### Changed

- **Hinweis zur gemischten Nutzung** umbenannt: Der Abschnitt in der README
  heißt jetzt „Wichtig bei gemischter Nutzung“ statt „Wichtig bei
  Firmenwagen“, ebenso der Hinweis in der Blaupause. DKV@Home gibt es nur für
  Firmenwagen, der Sonderfall sind private Fahrzeuge an derselben Wallbox.
  Der Inhalt bleibt gleich.

## [1.3.0] - 2026-11-08

### Added

- **Zwei Sensoren** am Gerät der Wallbox: „Verbrauch laut DKV“ (kWh) und
  „Erstattung laut DKV“ (Betrag in der Währung, die DKV meldet). Sie lesen
  `reimbursement` aus der Antwort, die die Integration ohnehin alle 30 Sekunden
  abfragt. Einheiten und Zeitraum sind Annahmen aus einer echten Installation
  (18,01 und 5,02 EUR, etwa 0,28 € je kWh); DKV nennt keinen Zeitraum, daher
  steht keiner im Namen. Meldet DKV keine Zahl, ist der Zustand „unbekannt“.

### Changed

- **README**: Beispiel für „Aktionen, wenn es nicht klappt“ der Blaupause
  (Hilfsschalter und Meldung aufs Handy) und der Hinweis, wann die Meldung
  kommt.
- Die Testdaten von `reimbursement` haben jetzt die echte Struktur
  (Kommazahlen statt ganzer Zahlen).

## [1.2.1] - 2026-11-08

### Changed

- **Blaupause an die erprobte Praxis angepasst**: Pause zwischen den Versuchen
  jetzt 2 Minuten statt 30 Sekunden (die bisherige eigene Automation brauchte
  bis zu 35 Minuten, die kuerzere Pause haette zu frueh aufgegeben), neue
  Eingabe „Wartezeit auf die Bestaetigung“ (30 s). Ohne dieses Warten konnte
  nach dem letzten Versuch faelschlich „nicht freigeschaltet“ gemeldet werden,
  obwohl die Session lief, weil der Schalter seinen Zustand verzoegert
  nachzieht.
- **Ausloeser nur beim Anschliessen** (`aus` -> `an`), nicht beim Start von Home
  Assistant und nicht bei `nicht verfuegbar` -> `an`. Sonst konnte ein Neustart
  oder ein Ausfall des Sensors bei noch angestecktem Auto eine zusaetzliche
  Session oeffnen.
- **Wartezeit vor dem ersten Versuch** (Voreinstellung 0 = sofort): Zeit, in der
  man noch die Partnerkarte vorhalten oder in der DKV-App freischalten kann. Sie
  endet sofort, sobald jemand freigeschaltet hat, und die Blaupause startet dann
  nichts.
- **Fahrzeugerkennung** (optional, aus in der Voreinstellung): Ein Sensor mit
  dem Fahrzeugnamen (zum Beispiel aus evcc) und der Name des Firmenfahrzeugs
  begrenzen die Freischaltung auf dieses Fahrzeug. evcc erkennt das Fahrzeug
  erst nach dem Anschliessen, deshalb wartet die Blaupause bis zu einer
  einstellbaren Zeit auf den Namen.
- **Hinweis fuer Firmenwagen** in Beschreibung und README: Laden auch private
  Fahrzeuge an der Wallbox, darf der Sensor nur fuer das Firmenfahrzeug „an“
  melden, sonst wuerde deren Strom ueber die Firmenkarte erstattet.

## [1.2.0] - 2026-11-08

### Removed

- **Automatisches Freischalten als Option der Integration** (Sensor
  „Fahrzeug angeschlossen“ in den Einstellungen) samt Ereignis
  `dkv_at_home_unlock_failed` und Benachrichtigung. Die Entscheidung, wann
  gestartet wird, gehoert in eine Automation, nicht in die Integration. Wer die
  Option aus 1.1.0 benutzt hat, richtet stattdessen die Blaupause ein (siehe
  unten). Eine gespeicherte Option bleibt ohne Wirkung stehen.

### Added

- **Blaupause** `blueprints/automation/dkv_at_home/auto_unlock.yaml`:
  schaltet die Wallbox frei, sobald ein Fahrzeug angeschlossen ist, mit
  Wiederholung (DKV bestaetigt nur, solange die Wallbox laden darf), ohne
  zweite Session, mit eigenen Aktionen bei Scheitern. Per Link importierbar,
  in den Tests gegen den Fake-Server gelaufen.
- **Diagnose** zeigt die Zahlungsmethoden des Kontos (Art, Aussteller,
  Pruefstatus und Kennzeichen, nie Kennung oder Hinweise zur Karte), damit sich
  z. B. eine Partnerkarte erkennen laesst.
- **Diagnose** enthaelt die Werte von `reimbursement` (nur Betraege).
- **README**: Plaketten fuer den Stand der CI und der taeglichen DKV-Pruefung.

### Changed

- **Mindestversion** Home Assistant 2025.1.0 in `hacs.json` (getestet in der CI,
  deckt etwa 96 % der Installationen ab).
- **Zeitgesteuerte Workflows** schalten sich bei jedem taeglichen Lauf selbst
  wieder ein. GitHub hatte die HACS-Pruefung wegen 60 Tagen ohne Aktivitaet
  abgeschaltet; sie lief seit Juni nicht mehr.
- **README und Fehlervorlage** weisen darauf hin, dass Home Assistant der
  Diagnose-Datei Systeminformationen und die Liste der installierten eigenen
  Integrationen hinzufuegt, und wie man diesen Block vor dem Teilen entfernt.

## [1.1.0] - 2026-11-08

### Added

- **Automatisches Freischalten** (optional): In den Einstellungen der
  Integration einen Sensor „Fahrzeug angeschlossen“ waehlen. Meldet er „an“,
  startet die Integration die Session selbst, mit bis zu 10 Wiederholungen im
  Abstand von 30 Sekunden, weil DKV den Start nur bestaetigt, solange die
  Wallbox laden darf. Bei endgueltigem Scheitern: Ereignis
  `dkv_at_home_unlock_failed` und Benachrichtigung. Ersetzt eine eigene
  Automation.
- **Diagnose**: enthaelt jetzt die Werte von `reimbursement` (nur Betraege),
  damit sich Verbrauch und Erstattung als Sensoren umsetzen lassen.
- **README**: Plaketten fuer den Stand der CI und der taeglichen DKV-Pruefung.

### Changed

- **Zeitgesteuerte Workflows** schalten sich bei jedem taeglichen Lauf selbst
  wieder ein. GitHub hatte die HACS-Pruefung wegen 60 Tagen ohne Aktivitaet
  abgeschaltet; sie lief seit Juni nicht mehr.
- **Mindestversion** Home Assistant 2025.1.0 in `hacs.json` (getestet in der CI,
  deckt etwa 96 % der Installationen ab). Aeltere Versionen installiert HACS
  nicht mehr.

## [1.0.32] - 2026-11-08

### Added

- **Diagnose-Download** (Geraeteseite > Diagnose herunterladen) fuer
  Fehlerberichte: Versionen, Zustand und die Struktur der DKV-Antworten
  (Schluessel und Typen), ohne Tokens, Kontonummer oder Kennungen.
- **Attribut `remote_start_stop_capable`** am Schalter: zeigt, was DKV zum
  Fernstart der Wallbox meldet (nur Information, es wird nichts blockiert).
- **README**: Abschnitt Fehlerbehebung neu, passend zum aktuellen Login.
- **Weitere Waechter**: keine Tokens, Kontonummern oder privaten Pfade im
  Repository (Test), keine Warnung und kein Fehler im Log bei normalem Betrieb,
  Pruefung von Tag, `manifest.json` und Changelog bei jedem Release,
  Workflow-Pruefung (actionlint) und Markdown-Pruefung in der CI,
  Tests auch gegen die aelteste unterstuetzte Home-Assistant-Version (2025.1),
  feste Ruff-Regeln im Repository, Dependabot fuer die CI-Aktionen.
- **Waechter-Tests**: README, Dialogtexte und Code muessen uebereinstimmen
  (Zahlen, Attribute, Fehlertexte, genannte Netzwerk-Eintraege, Links und
  Bilder); nicht genutzte Fehlertexte werden erkannt.

### Fixed

- **Debug-Log**: Beim Starten und Stoppen standen Kennung des Ladepunkts,
  Standort-Kennung, Session-Kennung und Vertragsdaten im Log, das Anwender in
  Fehlerberichte kopieren. Jetzt stehen dort nur noch Schluessel, Wahrheitswerte
  und Zustaende. Ein Waechter-Test prueft das kuenftig.
- **Einrichtungsdialog**: Zwei Fehlertexte, die nirgends angezeigt wurden
  (`wrong_auth_url`, `invalid_redirect_url`), entfernt.
- **Einrichtungsdialog**: Lehnt DKV einen eingefuegten Refresh-Token ab
  (`invalid_grant`), steht jetzt „Der eingefuegte Refresh-Token ist ungueltig
  oder abgelaufen“ statt „Verbindung fehlgeschlagen“.

## [1.0.31] - 2026-11-07

### Fixed

- **Gleichzeitige Token-Erneuerung**: Status-Abfrage und Start/Stopp liefen
  in getrennten Threads mit demselben Client. DKV rotiert den Refresh-Token;
  erneuerten beide gleichzeitig, wurde der zweite mit `invalid_grant`
  abgelehnt und die Integration verlangte eine Neuanmeldung. Aufrufe des
  Clients sperren sich jetzt gegenseitig.
- **Einrichtungsdialog**: Nach einem abgelaufenen Code wurde zwar ein neuer
  Anmeldelink erzeugt, im Formular stand aber kein Link. Jetzt wird vor dem
  Anzeigen immer ein gueltiger erzeugt.
- **Fehlende Texte** `reauth_successful` und `unknown` in den Uebersetzungen:
  nach der erneuten Anmeldung wurde der rohe Schluessel angezeigt.
- **Unerwartete Token-Antwort von DKV** (Feld fehlt oder kein JSON) gibt eine
  klare Fehlermeldung statt eines internen Fehlers.

### Added

- **Debug-Log der API-Struktur**: Beim ersten Abruf und bei jeder Aenderung
  wird die Struktur der Antworten (nur Schluessel und Typen, nie Werte) von
  Ladepunkt und Zahlungskarte protokolliert. So faellt auf, wenn DKV Felder
  aendert.
- **Tests**: API-Client, Einrichtungsdialog, Schalter, Token-Speicherung,
  Uebersetzungen; taegliche Pruefung der DKV-Login-Server in der CI.

## [1.0.30] - 2026-11-07

### Fixed

- **Einrichtungsdialog**: Der Hinweis nannte den falschen Eintrag im
  Netzwerk-Tab. Die Weiterleitung mit dem Code steht im `Location`-Header
  der Antwort auf `POST …/login-actions/authenticate?…` (Status 302), nicht
  beim Eintrag `auth?…`.
- **Einrichtungsdialog**: Der Hinweis „Der Browser fragt …“ gilt jetzt auch,
  wenn der Browser nicht nachfragt oder eine leere Seite zeigt.
- **README**: Abschnitt „Einrichtung“ beschrieb noch das alte Token-JSON-
  Verfahren und wurde auf den tatsaechlichen Ablauf umgestellt, mit
  Bildern und der Reihenfolge Link, Entwicklertools, Login.

## [1.0.29] - 2026-10-20

### Added

- **Ladevorgang stoppen**: `switch.turn_off` beendet die
  aktive Session per `POST …/bff-stationservices/charge-assist/ca/v2.1/
  session/stop` mit `{"chargeSessionId": <activeSessionId>}`. Endpunkt und
  Parameter stammen aus dem oeffentlichen JavaScript-Bundle der
  DKV-Web-App (`ng-station-services`), die `appToken`-Angabe uebernimmt
  den Platzhalter `{app-token}` der Web-App. Verifiziert am 2026-10-20
  mit einer laufenden Session (Start und Stopp ueber HA).

## [1.0.28] - 2026-10-20

### Fixed

- **Ladevorgang starten schlug mit HTTP 400 fehl** (`Cannot map null into
  type boolean`): Das DKV-Backend verlangt im Body von
  `station-management/session/start` jetzt zusaetzlich das Boolean-Feld
  `isHomeCharger`. Die Integration sendet es mit `true`, wie die
  At-Home-Web-App von DKV (ermittelt aus deren JavaScript-Bundle).

## [1.0.27] - 2026-10-20

### Changed

- **Diagnose Session-Start**: Zusaetzlich werden die verschachtelten
  Objekte `plugs`, `payments`, `contractsPermittedActions`, `newContract`
  und `currentMonthActiveContracts` auf DEBUG-Level geloggt.

## [1.0.26] - 2026-10-20

### Changed

- **Diagnose Session-Start**: Das Backend lehnt `session/start` mit
  HTTP 400 ab (`Cannot map null into type boolean`), es fehlt also ein
  Boolean-Feld im Request. Zur Ermittlung loggt die Integration auf
  DEBUG-Level die Schluessel und Boolean-Werte von Charge Point und Karte.

## [1.0.25] - 2026-04-30

### Fixed

- **Refresh-Token läuft nicht mehr nach wenigen Stunden ab**: Der bisher
  verwendete Keycloak-Client `dkv-portal` stellt nur kurzlebige Refresh-
  Tokens aus (gebunden an die *SSO Session Max* des DKV-Realms, in der
  Praxis nur wenige Stunden) und erlaubt den Scope `offline_access` nicht
  (Keycloak antwortet mit HTTP 302 → `error=invalid_scope`).
- **Wechsel auf den `dkv-app`-Client**: Die Integration verwendet jetzt
  denselben Keycloak-Client, mit dem die offizielle DKV-Mobile-App
  authentifiziert (verifiziert über die öffentliche
  „Mobility.Public"-Postman-Collection von DKV). Dieser Client erlaubt
  `offline_access` und liefert ein **Offline-Token** (typ `Offline`),
  das nicht an die SSO-Session gebunden ist.

### Changed

- **Redirect-URI auf das mobile Custom-Scheme umgestellt**: Der
  `dkv-app`-Client akzeptiert ausschließlich
  `com.dkv-mobility.app://oauth2redirect` (mit der bisherigen Web-URL
  `https://my.dkv-mobility.com/auth/callback` antwortet Keycloak mit
  HTTP 400 → `Invalid parameter: redirect_uri`).
- **Anmeldeanleitung umgeschrieben**: Da der Browser ein Custom-Scheme
  nicht laden kann, beschreibt das Anmeldeformular jetzt den Weg über
  die Browser-DevTools (Tab *Netzwerk* → letzten `auth?…`-Eintrag
  öffnen → Wert von *Location* aus den Response-Headers kopieren).
- **URL-Parser akzeptiert jeden Scheme**: `_parse_user_input` erkennt
  jetzt auch URLs, die nicht mit `http` beginnen, solange sie `code=`
  enthalten – damit kann die kopierte `com.dkv-mobility.app://…`-URL
  direkt eingefügt werden.
- Nach dem Update ist eine **einmalige Neu-Anmeldung** nötig: Der alte
  Refresh-Token wurde für `dkv-portal` ausgestellt und ist mit dem neuen
  `dkv-app`-Client nicht kompatibel. HA löst die Reauth automatisch aus,
  sobald der nächste Refresh-Versuch fehlschlägt.
- Im HA-Log (Level INFO) erscheint nach dem Code-Exchange der Token-Typ.
  Erwartet wird `Typ: Offline` – falls dort weiterhin `Typ: Refresh` steht,
  hat der DKV-Realm `offline_access` für `dkv-app` clientseitig deaktiviert.

## [1.0.24] - 2026-04-29

### Fixed

- **Login-Flow funktioniert wieder zuverlässig**: Die Integration verwendet
  jetzt `https://my.dkv-mobility.com/auth/callback` als Redirect-URI statt
  `/dashboard`. Die Callback-Seite ist eine statische Keycloak-Seite ohne
  JavaScript und **verbraucht den Authorization Code nicht** – die
  Race-Condition aus v1.0.23 (Dashboard-SPA frisst den Single-Use-Code
  beim Laden) entfällt damit komplett. Esc-Trick und DevTools-Blockierung
  sind nicht mehr nötig.

### Changed

- **PKCE wieder aktiviert (S256)**: Der `dkv-portal`-Client erzwingt PKCE
  zwingend (`Missing parameter: code_challenge_method`). Verifier und
  Challenge werden pro Login-Versuch generiert; der Verifier wird im
  `flow.context` persistiert, sodass er einen HA-Reconnect übersteht.
- **Scope `offline_access` entfernt**: Der `dkv-portal`-Client erlaubt
  diesen Scope nicht (`Invalid scopes`). Keycloak liefert weiterhin einen
  langlebigen Refresh-Token über die SSO-Session-Konfiguration des Realms.
- **Anleitung im Formular vereinfacht**: Die User landen jetzt auf einer
  Keycloak-„Page not found"-Seite und kopieren einfach die URL – keine
  zeitkritischen Tricks mehr.

## [1.0.23] - 2026-04-29

### Changed

- **Anleitung im Anmeldeformular überarbeitet**: Mit v1.0.22 wurde der
  PKCE-Mismatch-Fehler behoben, aber das DKV-Dashboard verbraucht den
  Authorization Code beim Laden selbst (Single-Use-Code → `Code not valid`).
  Die Beschreibung im Formular erklärt jetzt zwei Wege, den Code rechtzeitig
  abzugreifen:
  1. **Esc-Taste** direkt nach dem Login drücken, um das Dashboard-Laden
     zu stoppen und die URL aus der Adressleiste zu kopieren.
  2. **DevTools-Blockierung** der `/dashboard`-URL als Fallback, falls der
     Esc-Trick zu spät kommt.

## [1.0.22] - 2026-04-29

### Fixed

- **PKCE komplett entfernt – Root-Cause behoben**: Das DKV-Keycloak-Realm
  verwendet ein Custom-Theme, dessen JavaScript bei der Anmeldung den
  `code_challenge` durch den Portal-eigenen PKCE-Challenge ersetzt. Dadurch
  war ein erfolgreicher Code-Austausch mit HA's eigenem Verifier strukturell
  unmöglich – auch das Blockieren der Dashboard-URL in den DevTools half
  nicht, da die Überschreibung auf Keycloak-Server-Ebene stattfindet.
  Die Integration verwendet jetzt einen einfachen Authorization Code Flow
  (ohne `code_challenge` / `code_verifier`). Der „Code mismatch"-Fehler
  kann damit nicht mehr auftreten.
- **`prompt=login` hinzugefügt**: Die Auth-URL erzwingt jetzt immer eine
  frische Anmeldung, um SSO-Session-Interferenzen zu vermeiden.
- **Anmeldeformular vereinfacht**: Die DevTools-Blockier-Anleitung entfällt.
  Nutzer klicken einfach den Link, melden sich an und kopieren die URL.
- **Fehlermeldung `cannot_connect` korrigiert**: Enthielt bisher einen
  veralteten Hinweis auf DevTools-Blockierung.

## [1.0.21] - 2026-04-29

### Fixed

- **PKCE-Pair im Flow-Kontext gespeichert**: Der `code_verifier` wird jetzt
  in `self.context` persistiert und bei jedem Aufruf von `_ensure_pkce()`
  daraus wiederhergestellt. Damit überlebt das PKCE-Pair einen HA-Neustart
  oder eine Neu-Initialisierung des Flow-Objekts – der „Code mismatch"-Fehler
  (Keycloak: `PKCE verification failed: Code mismatch`) tritt nicht mehr auf.
- **`_reset_pkce()` löscht jetzt auch den Flow-Kontext**: Der bisherige
  manuelle Reset von `_pkce_verifier / _pkce_state / _pkce_auth_url` wurde
  durch den neuen Helper `_reset_pkce()` ersetzt, der zusätzlich die
  persistierten Einträge aus `self.context` entfernt.
- **„Code mismatch" vom abgelaufenen Code unterschieden**: Wenn Keycloak
  `invalid_grant` mit der Beschreibung „Code mismatch" zurückgibt (Code
  gehört zu einem anderen PKCE-Challenge, z. B. falscher Tab), wird jetzt
  der Fehler `wrong_auth_url` statt `code_expired` angezeigt.
- **Erklärungstext im Anmeldeformular ergänzt**: Die `description`-Felder
  in `strings.json`, `de.json` und `en.json` waren bisher leer. Es wird
  jetzt ein klickbarer Anmeldelink sowie eine Schritt-für-Schritt-Anleitung
  angezeigt, damit Benutzer wissen, was nach dem Login zu tun ist.

### Changed

- **Fehlermeldung `wrong_auth_url` präzisiert**: „Der Code gehört zu einem
  anderen Anmeldelink (falscher Tab oder alter Link). Ein neuer Link wurde
  generiert."
- **Debug-Logging erweitert**: Beim Generieren und beim Austausch des PKCE-
  Pairs wird jetzt der Verifier-Prefix geloggt, damit Mismatch-Fälle
  einfacher diagnostiziert werden können.

## [1.0.20] - 2026-04-28

### Fixed

- **UTF-8 BOM aus JSON-Dateien entfernt**: `strings.json`, `de.json` und
  `en.json` enthielten ein UTF-8 BOM (`EF BB BF`), das Python/HA beim Laden
  der Übersetzungen mit „unexpected character: line 1 column 1" ablehnt.

## [1.0.19] - 2026-04-28

### Fixed

- **`invalid_grant`-Fehler setzen PKCE-Paar zurück**: Wenn Keycloak den
  Code-Austausch mit `invalid_grant` ablehnt (Code bereits vom DKV-Server
  verbraucht, Code gehört zu einer anderen PKCE-Sitzung, o. ä.), wird das
  PKCE-Paar jetzt sofort zurückgesetzt und ein neuer Anmeldelink generiert.
  So kann der Benutzer direkt den neuen Link klicken, ohne die Seite neu
  laden oder die Integration neu starten zu müssen.
- **Neuer Fehlercode `code_expired`**: Klare Fehlermeldung statt des
  generischen „Verbindung fehlgeschlagen": „Code abgelaufen oder bereits
  verwendet – ein neuer Anmeldelink wurde generiert."

## [1.0.18] - 2026-04-28

### Fixed

- **State-Validierung entfernt** – Keycloak transformiert den State-Parameter
  intern und gibt einen anderen State zurück als der Client gesendet hat.
  Der State-Check aus v1.0.16/v1.0.17 hat daher jeden gültigen Login mit
  „State-Mismatch" abgebrochen. Der State-Check wird dauerhaft entfernt;
  die Sicherheit des PKCE-Flows wird ausschließlich durch den
  `code_verifier` / `code_challenge` (RFC 7636) gewährleistet – wie
  bereits in v1.0.9 festgelegt.

## [1.0.17] - 2026-04-28

### Fixed

- **PKCE-Paar wird bei falschem Anmeldelink zurückgesetzt**: Wenn der
  State-Wert in der eingefügten URL nicht zur aktuellen HA-Sitzung passt
  (z. B. weil der Benutzer einen Link aus einer früheren Sitzung verwendet
  hat), wird das PKCE-Paar jetzt zurückgesetzt und ein neuer Anmeldelink
  generiert. So kann der Benutzer sofort den neuen Link aus dem Formular
  klicken, ohne die Seite neu laden zu müssen.

### Changed

- **Fehlermeldung `wrong_auth_url` präzisiert**: Der Hinweis lautet jetzt
  „Veralteter Anmeldelink – ein neuer Link wurde generiert. Bitte jetzt
  den Link AUS DEM FORMULAR unten klicken und sich neu anmelden!", damit
  klar ist, dass ein frischer Link bereitsteht.

## [1.0.16] - 2026-04-28

### Changed

- **Anleitungstext vereinfacht**: Klarerer Hinweis auf "Request conditions"-Tab
  in Chrome DevTools (statt Strg+Shift+P). Deutliche Warnung dass der Login-Link
  immer direkt aus dem HA-Formular ge"ffnet werden muss.

### Fixed

- **State-Validierung im PKCE-Flow**: Wenn der Benutzer eine alte oder
  gespeicherte Anmelde-URL (aus dem Browser-Verlauf) statt des aktuellen
  Links aus dem HA-Formular verwendet, wird jetzt ein klarer Fehler
  angezeigt: "Falscher Anmeldelink verwendet" (statt kryptischem
  "PKCE verification failed: Code mismatch").
- **PKCE-Verifier wird bei Fehler nicht mehr zur"ckgesetzt**: Nach einem
  fehlgeschlagenen Code-Austausch bleibt das PKCE-Paar erhalten, sodass
  der Benutzer mit demselben Anmelde-Link erneut versuchen kann.

## [1.0.15] - 2026-04-28

### Changed

- **Authentifizierung: DevTools-Anfragen-Blockierung** – Die DKV-Website
  verarbeitet den Anmeldecode **serverseitig** (SSR/Next.js). Auch JavaScript
  deaktivieren hilft nicht, weil der Server den Code vor der Seitenlieferung
  verarbeitet. Lösung: Den Dashboard-Request im Browser blockieren (DevTools
  → Strg+Shift+P → "block" → Muster `https://my.dkv-mobility.com/dashboard*`),
  bevor der Login-Link geöffnet wird. Der Browser zeigt dann eine Fehlerseite,
  aber die Adressleiste enthält die URL mit dem unverbrauchten `?code=`.
- Anleitungstexte für Chrome (Strg+Shift+P) aktualisiert.

## [1.0.14] - 2026-04-28

### Changed

- **Authentifizierung: JavaScript-Blockierung als Pflichtschritt** – Die DKV-WebApp
  verbraucht den Authorization-Code sofort beim Laden der Seite und rotiert den
  Refresh-Token. Keycloak's Replay-Detection invalidiert dadurch die gesamte
  Session. Lösung: JavaScript für `my.dkv-mobility.com` vor dem Login kurz
  deaktivieren (Chrome: Schloss-Symbol → Website-Einstellungen → JavaScript →
  Blockieren), dann die URL aus der Adressleiste kopieren.
- Anleitungstexte für Chrome und Firefox aktualisiert.

### Added

- Token-Typ (`Offline` vs. `Refresh`) wird nach Code-Exchange und Token-Refresh
  ins HA-Log geschrieben (Level INFO) zur Diagnose von Ablaufproblemen.

## [1.0.13] - 2026-04-28

### Changed

- **Authentifizierung komplett umgestellt**: Statt die Weiterleitungs-URL zu
  kopieren (die von der DKV-Webapp sofort verbraucht wird), kopiert der Benutzer
  jetzt den `refresh_token` direkt aus dem Netzwerk-Tab der Browser-DevTools.
  Das ist zuverlässig und hat kein Timing-Problem.
- Anleitungstext und Fehlermeldungen auf den neuen Ablauf aktualisiert.
- Eingabefeld erkennt automatisch: Refresh-Token (beginnt mit `eyJ`),
  Weiterleitungs-URL (beginnt mit `https://`) oder Code-String.

### Fixed

- "Code not valid" (`invalid_grant`): Die DKV-SPA verbraucht den
  Autorisierungs-Code beim Laden der Seite – HA kam immer zu spät.

## [1.0.12] - 2026-04-28

### Added

- Detaillierte Fehler-Logs beim PKCE Token-Exchange: Keycloak-Antwort (HTTP-Status
  und Body) wird jetzt in HA-Logs (Ebene ERROR) ausgegeben, damit der genaue
  Ablehnungsgrund sichtbar ist (z. B. `invalid_grant`, `redirect_uri mismatch`).
- Debug-Log vor dem Token-Exchange zeigt `client_id`, `redirect_uri` und den
  Anfang des Codes – hilft bei der Diagnose von Konfigurationsproblemen.

### Fixed

- `_LOGGER` in `config_flow.py` fehlte; Fehler wurden kommentarlos verschluckt.

## [1.0.11] - 2026-04-28

### Fixed

- `_PKCE_REDIRECT_URI` auf `https://my.dkv-mobility.com/dashboard` korrigiert
  – Keycloak leitet immer zu `/dashboard` weiter, unabhängig vom gesendeten
  `redirect_uri`-Parameter. Authorize-Request und Token-Exchange müssen
  übereinstimmen, sonst schmä ht Keycloak den Code-Exchange.
- Anleitungstext und Fehlermeldungen auf `…/dashboard?state=…` aktualisiert.

## [1.0.10] - 2026-04-28

### Fixed

- Redirect-URI wird nun dynamisch aus der eingefügten URL extrahiert – Keycloak
  leitet je nach Konfiguration zu `/dashboard` statt `/` weiter, was zuvor
  zu einem `cannot_connect`-Fehler beim Token-Exchange führte.
- Anleitungstext korrigiert: Netzwerk-Tab-Suche nach URL die
  `my.dkv-mobility.com/` enthält *und* `?state=` – nicht mehr hartkodiert
  auf `/?state=`.
- Flake8 E501 behoben (Zeile 53 zu lang).

## [1.0.9] - 2026-04-28

### Fixed

- Removed Keycloak state-parameter check – Keycloak transforms the state value
  internally, causing a false "state mismatch" error. PKCE `code_verifier`
  provides equivalent security.
- Removed legacy token-JSON input path – short-lived tokens were the root cause
  of the recurring `invalid_grant` errors. Only the PKCE offline-token flow is
  now accepted.
- Fixed JSON syntax error in `reauth_confirm` step definition.
- Setup instructions clarified: F12 / Network tab must be opened on the DKV
  login page *before* clicking the login button.
- Field label and error messages updated to reflect redirect-URL-only input.

## [1.0.8] - 2026-04-28

### Added

- OAuth PKCE flow with `offline_access` scope: the integration now requests a
  Keycloak offline token so sessions no longer expire after a few hours.
- Config flow generates a ready-made DKV login URL – no browser devtools needed
  to start the auth flow.
- Input field now accepts both the full redirect URL (containing `?code=`) and
  the legacy token JSON, so existing manual setups still work.
- New error keys: `invalid_input`, `invalid_redirect_url`, `state_mismatch`.

### Changed

- Setup instructions updated: the redirect URL is retrieved from the browser's
  Network tab (F12) instead of the address bar, because the DKV portal
  immediately navigates away after login.

## [1.0.2] - 2026-04-25

### Added

- Initial public release of the DKV@Home custom integration.
- Config flow for token JSON setup.
- Switch entity to start charging sessions.
- Coordinator-based polling for charge-point status.

### Notes

- Stopping a session via API is currently not supported.
