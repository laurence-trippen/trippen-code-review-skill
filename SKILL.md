---
name: trippen-code-review-skill
description: Erstellt für den aktuellen Git-Branch eine logische Review-Karte als offline lesbare HTML-Datei — Kapitel in Lesereihenfolge (Fundament → Features → Querschnitt → Rauschen), Domain/Subdomain, Aufmerksamkeitsstufe und belegte Begründung pro Datei. Für große PRs, bei denen unklar ist, wo man mit dem Review anfangen soll.
argument-hint: "[base-branch]"
disable-model-invocation: true
allowed-tools: Bash(git log *) Bash(git diff *) Bash(git merge-base *) Bash(git rev-parse *) Bash(git remote *) Bash(git status *) Bash(git show *) Bash(git branch *)
---

# PR Review Map

Erzeuge für den aktuellen Branch eine Review-Karte: ein JSON nach `${CLAUDE_SKILL_DIR}/schema.json`,
gerendert mit `${CLAUDE_SKILL_DIR}/scripts/render.py` zu einer einzelnen HTML-Datei.
Du schreibst **nur das JSON**. Das HTML entsteht ausschließlich über das Skript — nie selbst HTML schreiben.

## Ausgangslage

- Aktueller Branch: !`git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "(kein Git-Repo)"`
- Standard-Branch laut Remote: !`git rev-parse --abbrev-ref origin/HEAD 2>/dev/null || echo "(origin/HEAD nicht gesetzt)"`
- Nicht committete Änderungen: !`git status --short 2>/dev/null | head -20`
- Remote: !`git remote get-url origin 2>/dev/null || echo "(kein origin)"`

Argument (optionaler Base-Branch): $ARGUMENTS

## Schritt 1 — Vergleichsbasis bestimmen

1. Base = Argument, falls angegeben. Sonst der Standard-Branch von oben (ohne `origin/`-Präfix, falls lokal vorhanden).
   Sonst den ersten existierenden aus `main`, `master`, `develop`. Ist nichts davon eindeutig: den Nutzer fragen.
2. `BASE_SHA=$(git merge-base <base> HEAD)` und `HEAD_SHA=$(git rev-parse --short HEAD)`.
3. Abbrechen mit kurzer Meldung, wenn `git diff --name-only <base>...HEAD` leer ist.
4. Gibt es nicht committete Änderungen, darauf hinweisen: Sie sind **nicht** Teil der Karte.

## Schritt 2 — Rohdaten sammeln

Immer mit drei Punkten (`<base>...HEAD`), damit nur die Änderungen des Branches zählen:

```bash
git log --reverse --format='--- %h %s%n%b' <base>..HEAD          # Commits mit Body
git diff --numstat -M <base>...HEAD                              # Zeilen pro Datei
git diff --name-status -M <base>...HEAD                          # A/M/D/R + alter Pfad
git log --format='%h %s' <base>..HEAD -- <pfad>                  # Commits pro Datei
git diff <base>...HEAD -- <pfad>                                 # Diff einer Datei
```

**Kontext sparen:** Nie den gesamten Diff auf einmal holen. Zuerst `--numstat` und `--name-status`,
dann Dateien einzeln oder in kleinen Gruppen lesen. Lockfiles, generierte Dateien, Snapshots,
Build-Artefakte und Dateien unter `docs/reviews/` nicht lesen — sie gehen direkt ins Kapitel `noise`.
Binärdateien (`-` in numstat) mit 0/0 Zeilen eintragen.
Pfade und Status immer aus `--name-status` nehmen: `--numstat` schreibt Umbenennungen verkürzt
(`src/{old.ts => new.ts}`). Bei `R…` ist die zweite Spalte `oldPath`, die dritte `path`.

## Schritt 3 — Einordnen

Für jede Datei festlegen (Werte siehe `schema.json`):

**domain:** `frontend` (Web-UI), `mobile` (iOS/Android/Flutter/RN-App), `backend` (Server, API, Jobs),
`shared` (von mehreren Seiten genutzte Typen/Pakete), `infra` (CI, Docker, IaC, Build-Config, Lockfiles), `docs`.

**subdomain:** `contract` (DTOs, API-Schemas, OpenAPI/GraphQL, gemeinsame Typen) · `data` (Entities, Models,
Migrations) · `data-access` (Repositories, Queries, DAOs) · `logic` (Services, Use Cases, Domain-Logik, Middleware
mit Fachregeln) · `endpoint` (Controller, Routen, Handler, Resolver) · `page` (Seite, Route, Screen) ·
`component` (UI-Komponente, View, Widget) · `state` (Store, Hooks, ViewModel, Bloc/Provider) ·
`api-client` (HTTP-/API-Aufrufe im Client) · `test` · `config` · `infra` · `generated` · `other`.

**attention:**
- `read` — Geschäftsregeln, Berechtigungen/Sicherheit, Geld, Datenmodell und Migrations, Nebenläufigkeit,
  alles schwer Rückgängigzumachende, öffentliche API-Verträge.
- `check` — Verdrahtung, UI ohne Logik, Repositories mit einfachen Queries, Tests.
- `skim` — mechanische Änderungen, Umbenennungen, Formatierung, generierter Code, Lockfiles, Config-Einzeiler.

Im Zweifel eine Stufe höher. Ziel: bei typischen PRs höchstens ein Drittel der Dateien `read`.

## Schritt 4 — Kapitel bilden (Lesereihenfolge)

Reihenfolge der Kapitel ist fest, Kapitel ohne Dateien weglassen:

1. **`foundation`** (genau eins, falls vorhanden) — alle `data`- und `contract`-Dateien, die von mehr als einem
   Feature genutzt werden oder die Basis des PRs bilden. Reihenfolge: Migrations → Models/Entities → Verträge/Typen.
2. **`feature`** (mindestens eins) — ein Kapitel pro für Nutzer sichtbarem Verhalten bzw. pro Ablauf.
   Titel aus Nutzersicht („Mitglied einladen“, nicht „FamilyService“). Features, auf die andere aufbauen, zuerst.
   Dateien **von außen nach innen** entlang eines Requests:
   Backend `endpoint` → `logic` → `data-access`, dann Frontend/Mobile `page` → `component` → `state` → `api-client`,
   zuletzt die `test`-Dateien dieses Features.
   Feature-spezifische `data`-Dateien, die nur hier gebraucht werden, dürfen am Kapitelanfang stehen.
3. **`crosscutting`** — Config, CI, Infra, Dependencies (`package.json` usw.), Middleware/Auth ohne klaren
   Feature-Bezug, Tests ohne Feature-Bezug.
4. **`noise`** — generierter Code, Lockfiles, reine Umbenennungen, reine Formatierung, Snapshots.

Hat der PR kein erkennbares Nutzerverhalten (z. B. Refactoring), sind die Features die einzelnen Umbauten
(„Repository-Schicht eingeführt“).

Jede geänderte Datei kommt in **genau einem** Kapitel vor.

## Schritt 5 — Begründungen (das Wichtigste)

`why` beantwortet: *Warum* kam die Datei hinzu bzw. warum änderte sie sich — nicht *was* geändert wurde
(das gehört in `keyChanges`).

- `whySource: "commit"` — wenn eine Commit-Message, die diese Datei berührt, den Grund nennt.
- `whySource: "diff"` — wenn der Grund aus dem Code eindeutig hervorgeht (z. B. neuer Parameter wird überall durchgereicht).
- `whySource: "unknown"` und `why` exakt `"Grund nicht ersichtlich"` — wenn keins von beidem zutrifft.
  **Niemals einen plausibel klingenden Grund erfinden.** Ein ehrliches „unbelegt“ ist für das Review wertvoller.

`keyChanges`: höchstens 5 kurze Sätze, bei `skim` meist leer.
`reviewHints`: höchstens 3 konkrete Prüfpunkte (fehlende Validierung, Race Condition, N+1, fehlender Test,
Breaking Change). Nur wenn wirklich etwas auffällt — keine generischen Hinweise wie „Code prüfen“.

## Schritt 6 — Überblick und Meta

- `overview.summary`: 2–4 Sätze aus Nutzer- bzw. Produktsicht.
- `overview.entryPoints`: wo das neue Verhalten beginnt (Route, Endpunkt, Screen, Job, CLI-Befehl).
- `overview.hotspots`: höchstens 5, jede Datei muss `attention: "read"` haben.
- `overview.openQuestions`: Fragen an den Autor, die Diff und Commits nicht beantworten. Leer lassen, wenn keine.
- `chapter.estimatedMinutes`: grob `read` ≈ 1 Min. pro 25 geänderte Zeilen, `check` ≈ 1 Min. pro 60, `skim` ≈ 0;
  pro Kapitel aufrunden, mindestens 1.
- `meta.stats` exakt aus den Dateien summieren; `commits` = Anzahl aus `git log <base>..HEAD`.
- `meta.fileUrlTemplate` aus dem Remote ableiten, sonst weglassen:
  GitHub → `https://github.com/<owner>/<repo>/blob/{commit}/{path}`,
  GitLab → `https://gitlab.com/<owner>/<repo>/-/blob/{commit}/{path}`.
  SSH-URLs (`git@github.com:owner/repo.git`) entsprechend umwandeln.
- `meta.generatedAt` im ISO-Format mit Zeitzone.

Alle Texte auf Deutsch (die Oberfläche ist deutsch). Code-Bezeichner, Pfade und Routen unverändert lassen.

## Schritt 7 — Schreiben, prüfen, rendern

1. Slug = Branch-Name mit `/` → `-`. JSON nach `docs/reviews/<slug>.json` schreiben (Ordner bei Bedarf anlegen).
   Existiert die Datei schon, überschreiben — sie gehört zum alten Stand des Branches.
2. Rendern (validiert automatisch):
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render.py" docs/reviews/<slug>.json
   ```
3. Bei Fehlern das JSON korrigieren und erneut rendern. Nach drei erfolglosen Versuchen aufhören und die
   verbleibenden Fehler melden — nicht mit `--no-validate` umgehen.
4. **Nichts committen.** Ob die Review-Dateien ins Repo gehören, entscheidet der Nutzer.

## Schritt 8 — Rückmeldung

Kurz, ohne die Karte nachzuerzählen:
- Pfad der HTML-Datei (öffnen per Doppelklick, funktioniert offline)
- Anzahl Kapitel und Dateien, davon `read`
- Die Hotspots als Liste
- Wie viele Begründungen `unknown` sind — bei mehr als einem Viertel darauf hinweisen,
  dass die Commit-Messages wenig Kontext liefern
- Hinweis, falls nicht committete Änderungen ignoriert wurden
