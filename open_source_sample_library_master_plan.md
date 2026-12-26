# Project Blueprint: Open-Source AI Sample Library (Splice / FL Cloud Alternative)

> **Instructions for Claude**
>
> 1. Read this whole document before starting. Then work only on the **Phase** and **Task** I name.
> 2. One task = one branch = one PR. When the PR is open and CI is green, stop and wait for my review. I do the merging.
> 3. Section 2 holds the project decisions. Follow them. If one looks wrong or blocks the task, say so before writing code.
> 4. Ask before coding only when the answer would change the schema, a public API, a dependency, or licensing. For smaller gaps, choose the simplest option and list it under "Assumptions" in the PR.
> 5. Do not build ahead. If you spot useful work outside the task, list it under "Follow-ups" in the PR.
> 6. Check the current docs for library APIs, versions, and licenses instead of relying on memory.
> 7. Report results honestly. If something was not run or does not work, say so in the PR.

## 1. Project Overview & Goals

Build a desktop sample library that makes finding a sound as fast as Splice or FL Cloud, using openly licensed audio, my own local folders, and open-source audio analysis models.

### Core features

* **Ingestion:** Import audio from local folders and approved open sources, with license and attribution recorded for every file.
* **Automatic analysis:** Tag each sample by category, one-shot vs. loop, BPM, musical key, and descriptive tags (e.g., "punchy", "lo-fi", "analog").
* **Fast discovery:** Instant search, combined filters, waveform previews, "find similar", and drag-and-drop into a DAW.

### v1 is done when

* I can point the app at a folder of 10,000 samples, and an interrupted import or analysis resumes without redoing finished work.
* I can find a sound by filter, by keyword, or by description (*"dusty vinyl snare"*), and preview it using only the keyboard.
* I can drag a result into FL Studio and the original file lands on the channel rack or playlist.
* I can correct a wrong tag, and re-running analysis never overwrites my correction.
* I can export correct credits for the samples I used.

### Not in v1

User accounts, cloud sync, a public website, mobile, sample generation, and training custom models. A VST3 plugin is an optional Phase 9, after v1.

## 2. Project Decisions

These are defaults. **I should confirm or change them before Phase 1**, because each one affects the architecture.

| Question | Default for v1 | What changes if I pick differently |
|---|---|---|
| Desktop or web? | Local, single-user desktop app | A public site needs accounts, object storage, Postgres, and the right to redistribute every sample |
| Main OS and DAW? | Windows + FL Studio | Changes which platform drag-and-drop and packaging are tested on first |
| Is drag-and-drop required? | Yes, so the app uses Tauri | Without it, a plain browser app is enough |
| Personal or commercial? | Personal, non-commercial | Commercial use needs a Freesound API agreement and a new license review of every dependency and model |
| Hardware for tagging? | Must work on CPU; use CUDA or MPS when available | Affects batch size and speed, not design |
| Budget? | $0: free tools, models, and services only | Paid code signing makes public installs smoother (see Costs) |
| Library size? | 10,000 samples at launch, designed for 50,000 | Well beyond 100,000 may need an approximate vector index |

### Costs

Everything needed for v1 must be free. Ask me before adding anything that costs money, needs a payment card, or has a free tier we could outgrow.

* **Optional, only if I share the app publicly:** Windows code signing (Microsoft's service is about $10/month and has eligibility limits) and the Apple Developer Program ($99/year). Unsigned builds are fine for my own use.
* **Only if the project becomes commercial:** Freesound API and Essentia licenses are negotiated with UPF/MTG. JUCE is free under AGPLv3, or under its Starter tier up to $20,000 annual revenue or funding.

Record later decisions in `docs/decisions.md`: date, decision, and reason, in a few lines each.

## 3. Engineering Standards & Anti-"AI Slop" Rules (MANDATORY)

* **Keep it simple and readable (KISS):** Write direct code a human can easily debug. No clever one-liners, speculative abstractions, or class hierarchies where a function will do. Add an abstraction only when a second real use exists.
* **No boilerplate bloat:** No redundant comments, unused imports, dead code, or placeholder implementations. Comments explain *why*, not *what*.
* **Small, focused functions:** Each function does one clear thing. If a file passes ~300 lines, consider splitting it by responsibility.
* **Few dependencies:** Each new dependency needs a one-line reason and its license in the PR. Commit lockfiles.
* **Strict typing and formatting:**
  * **Python:** Type hints everywhere, `ruff` for linting and formatting, `mypy --strict` on our own code, `pytest` for tests.
  * **TypeScript:** `strict: true`, ESLint + Prettier, no `any`. Generate API types from the FastAPI OpenAPI schema instead of writing them twice.
* **Explicit errors:** Catch only exceptions you can handle, and never swallow one silently. One corrupt file must not stop a batch: record the error against that file, log it, and continue.
* **Meaningful tests:** Every feature or fix includes tests of behavior, including failure cases. Do not write tests that only prove a mock was called. Never weaken or delete a test just to make CI pass.
* **Safe file handling:** Never modify, move, or delete the user's original audio. Guard against path traversal when serving or extracting files. Pass `ffmpeg` arguments as a list, never through a shell string. Bind the API to `127.0.0.1` only.
* **No secrets in Git:** Keep keys in `.env`, commit `.env.example`, and never log tokens.

## 4. GitHub Workflow, CI & Pull Requests

* **Branches:** Never commit directly to `main` or `dev`. Task branches start from `dev`, and their PRs go into `dev`. `main` holds only versions I have tried myself: at the end of each phase, one PR goes from `dev` into `main`. Use descriptive names (`feat/phase-1-db-schema`, `fix/bpm-detection-timeout`).
* **Pull requests:** Aim for under ~400 changed lines, excluding lockfiles and generated code. Split larger tasks. Describe **What changed**, **Why**, **How to test**, and **Assumptions / Follow-ups**. Add a screenshot for UI changes.
* **Before opening a PR:** Run `just check`, which runs the same checks as CI, and review your own diff.
* **CI (`.github/workflows/ci.yml`)**, on pull requests and pushes to `main` or `dev`:
  * **Backend:** install from lockfile → `ruff check` → `ruff format --check` → `mypy` → `pytest` with coverage report.
  * **Frontend:** `npm ci` → ESLint → Prettier check → `tsc --noEmit` → `vitest` → production build.
  * **Dependency audit:** Scan both lockfiles. Fail on high-severity issues that have a fix available; report the rest.
* **Keep CI fast:** Cache dependencies. Never download real sample packs, install PyTorch, or run model inference in CI. Keep ML packages in an optional dependency group.

Mocks keep CI fast but cannot show that the real model works. Mark real-model and real-`ffmpeg` tests `@pytest.mark.local`, run them with `just test-local`, and paste the result into any PR that touches analysis code.

## 5. Tech Stack

| Area | Choice | Reason |
|---|---|---|
| Desktop shell | Tauri v2 + `tauri-plugin-drag` | Browsers cannot reliably drag real files into a DAW |
| Frontend | React + Vite + TypeScript + Tailwind | A local app gains nothing from Next.js server rendering |
| Waveforms | Precomputed peaks drawn on canvas; WaveSurfer.js only for the active sample | One WaveSurfer instance per row is too slow for long lists |
| API | Python + FastAPI, managed with `uv` | The audio ML ecosystem is Python-first |
| Database | SQLite (WAL mode) + FTS5, with migrations | No server to install |
| Vector search | Exact cosine search over a NumPy matrix in memory | 50,000 × 512 floats is ~100 MB. Add an index only if measurements require it |
| Audio analysis | `librosa`, `soundfile`, `ffmpeg` | Permissive Python libraries; check the license of the `ffmpeg` build we ship |
| Text/audio model | LAION-CLAP through Hugging Face `transformers`, with a pinned model revision | One model covers categories, text search, and similarity |
| Task runner | `just` | Works on Windows, unlike a typical `Makefile` |

**Licensing trap:** Essentia is AGPLv3, and its pretrained models are CC BY-NC-SA. Do not add either without my approval.

### Folder structure

```text
/backend
  /app
    /api          # routes and request/response models
    /db           # schema, migrations, queries
    /ingest       # one module per source
    /analysis     # tempo, key, loop detection, CLAP
    /search       # filters, full-text, vector
  /tests
/frontend         # React app
  /src-tauri      # desktop shell
/docs             # decisions.md, sources.md
CLAUDE.md
justfile
```

## 6. Data Model

Keep facts about the file, machine guesses, and my corrections separate. That lets analysis be re-run safely.

* **`samples`**: `id`, `sha256` (unique), `filename`, `filepath`, `source_id`, `duration_ms`, `sample_rate`, `channels`, `file_size`, `status` (`pending` / `analyzed` / `failed` / `missing`), `error`, `created_at`
* **`sources`**: `id`, `kind`, `source_url`, `title`, `author`, `license_id`, `license_url`, `license_evidence`, `retrieved_at`
* **`analysis`**: `sample_id`, `sample_type` (`one_shot` / `loop` / `unknown`), `bpm`, `bpm_confidence`, `key_root`, `key_mode`, `key_confidence`, `category`, `sub_category`, `category_confidence`, `peak_db`, `loudness`, `analysis_version`
* **`user_overrides`**: `sample_id`, `field`, `value`. Always wins over `analysis`.
* **`tags`** and **`sample_tags`**: with an `origin` of `source`, `filename`, `model`, or `user`. Use tables rather than a JSON column so tags can be indexed and filtered.
* **`embeddings`**: `sample_id`, `model_id`, `vector`. Never compare vectors from different models.
* **`collections`** and **`collection_samples`**

Rules:

* `bpm` and key are nullable. An empty value is better than a confident wrong one: most one-shots have no BPM, and many drums have no useful key.
* Store keys as root + mode with one spelling for each pitch (C#, not Db), and convert for display.
* A duplicate file found in a second place adds a location or source record. It must not lose either file's attribution.

## 7. Licensing & Source Rules

"Free to download" does not mean openly licensed. Many free packs allow use in music but forbid redistribution.

* **Allowed from online sources by default:** CC0, public domain, and CC BY (record the version).
* **Rejected by default:** NonCommercial, NoDerivatives, ShareAlike, Sampling+, and missing or unclear licenses.
* **Local folders:** Always allowed for personal use. Mark the license `unknown` unless I supply it, show that in the UI, and never treat those files as redistributable.
* **Attribution:** Store title, author, source URL, license name and version, and license URL at import time. The original page may disappear.
* **`docs/sources.md`:** Before writing any importer, record the source's terms, API limits, and what we may store. I approve it before coding starts.

### Freesound needs permission first

Freesound's API terms allow only limited intermediate copies and bar using the API to build a similar database. A permanent, bulk-imported library may break them **even when each sound is CC0**. API use is also free only for non-commercial purposes.

Therefore, do not build a bulk Freesound importer unless I confirm that Freesound (UPF/MTG) has given written permission. Without it, the options are:

* a live Freesound search that shows results without building a local copy of the catalog, or
* importing files I downloaded myself through the local folder importer.

If an integration is approved: original files require OAuth2, while previews need only a token. The documented limits are 60 requests/minute and 2,000/day in general, and 30/minute and 500/day for original downloads. Make these configurable, and back off on HTTP 429.

## 8. Phased Implementation Plan

The order gets a usable app early and tests the riskiest parts first. A phase is complete only when its **Done when** line has been demonstrated.

### Phase 0: Prove the Risky Parts (throwaway code, not merged)

* **Task 0.1: Drag-and-drop.** Build a minimal Tauri window that drags one WAV into FL Studio.
* **Task 0.2: Tagging quality.** Run CLAP on ~100 varied samples I provide with correct labels. Report accuracy per category, seconds per file on my hardware, and the worst mistakes.
* **Done when:** Both results are in `docs/decisions.md`, and I have chosen to continue or change approach.

### Phase 1: Repository, CI & Schema

* **Task 1.1:** Create the folder structure, `.gitignore`, `README.md`, PR template, `.env.example`, and a project `LICENSE` (ask me which). Add a `CLAUDE.md` under ~60 lines with the commands, key rules, and a link to this plan.
* **Task 1.2:** Configure `ruff`, `mypy`, `pytest`, ESLint, Prettier, `vitest`, and the `justfile`.
* **Task 1.3:** Add the CI workflow. I will enable branch protection on `main` and `dev`.
* **Task 1.4:** Implement the Section 6 schema with migrations and tests.
* **Done when:** A fresh clone runs with two or three documented commands on my OS, and CI passes on a PR.

### Phase 2: First Usable App (local files only)

* **Task 2.1:** Import a local folder: scan, hash with SHA-256, skip duplicates, read metadata, and record failures. Support WAV, AIFF, FLAC, MP3, and OGG. Imports can be stopped and resumed.
* **Task 2.2:** Generate and cache waveform peaks. Play the original file directly where the webview supports it, and create a cached WAV only for formats it cannot play. Do not use MP3 previews for loops, because encoder padding breaks seamless looping.
* **Task 2.3:** Add the API: `GET /api/samples` (pagination and filename search), `GET /api/samples/{id}/audio` (byte-range support), and `POST /api/imports` with progress.
* **Task 2.4:** Add a virtualized sample list with playback, waveform, and keyboard control: `Up`/`Down` to browse and auto-preview, `Space` to replay. Moving on stops the previous sound immediately.
* **Task 2.5:** Add native drag-and-drop of the original file.
* **Done when:** I can import a real folder, browse it by keyboard, and drag a sample into FL Studio.

### Phase 3: Analysis & Tagging

* **Task 3.1: Worker.** Process pending samples in a separate process, in batches (start at 50 files, configurable). Commit after each batch, and load the model once per process.
* **Task 3.2: Clues first.** Read BPM, key, and category from filenames, folder names, and embedded metadata (`Kick_Punchy.wav`, `Loop_120bpm_Am.wav`). These are often more reliable than audio analysis.
* **Task 3.3: Technical analysis.**
  * Duration, peak, and loudness. Very short sounds need a fallback, because standard LUFS measurement uses 400 ms blocks.
  * One-shot vs. loop, from duration, onsets, and whether the length fits a whole number of beats at a plausible tempo.
  * BPM for loops only. Check for half-time and double-time errors, and use loop length to refine the estimate.
  * Key only for tonal material. `librosa` has no ready-made key detector, so match its chroma features against standard key profiles.
  * Measure leading and trailing silence, but never trim the file: trimming a loop changes its timing.
* **Task 3.4: CLAP.** Resample to the rate the model expects. Classify in two steps (category, then sub-category) using several prompt phrasings per label. Below a confidence threshold, store `unknown`. Save the embedding.
* **Task 3.5: Evaluation.** Add `just eval`, which scores the pipeline against a labeled set of at least 200 samples and prints per-category precision and recall, BPM accuracy (±1 BPM), and key accuracy. Tune on one part of the set and report on the rest. Any PR that changes analysis includes before and after numbers.
* **Done when:** Main-category accuracy is at least 80% on the held-out samples (adjust after Phase 0), and stopping the worker mid-run loses at most one batch.

**Starting taxonomy** (kept in one config file):

* Drums: Kick, Snare, Clap, Hi-Hat, Cymbal, Tom, Percussion, Full Loop
* Bass: 808/Sub, Synth Bass, Bass Guitar
* Synth: Lead, Pad, Pluck, Stab/Chord
* Keys, Guitar, Strings, Brass/Wind
* Vocals: Phrase, Chop, Spoken
* FX: Riser, Impact, Sweep, Texture, Foley

Treat genre as an optional tag, not a required field. A single kick rarely has one correct genre.

### Phase 4: Search

* **Task 4.1:** Add filters to `GET /api/samples`: `category`, `sub_category`, `bpm_min`, `bpm_max`, `key`, `sample_type`, `tags`, and `license`. Filters combine with AND; multiple values within one filter combine with OR. Return result counts per filter option.
* **Task 4.2:** Add full-text search over filenames, tags, and authors.
* **Task 4.3:** Add `GET /api/samples/{id}/similar` and search by description. Apply filters *before* ranking by similarity, so filtered searches still return a full page.
* **Task 4.4:** Add `PATCH /api/samples/{id}` to save corrections as user overrides.
* **Task 4.5:** Add `just bench` with a generated 50,000-row database. Add indexes based on `EXPLAIN QUERY PLAN`, not guesses.
* **Done when:** On my machine, 95% of filter and keyword requests finish in under 100 ms and similarity requests in under 200 ms. Search by description has its own reported time, because the text model must run first.

### Phase 5: Full Discovery UI

* **Task 5.1:** Add the category tree, BPM range, key selector, one-shot/loop toggle, tags, and clear-all. Debounce the search box and ignore out-of-date responses.
* **Task 5.2:** Add badges, tag editing, and "Find Similar". Mark low-confidence values as uncertain.
* **Task 5.3:** Add favorites and collections.
* **Task 5.4:** Design the empty, loading, error, analysis-in-progress, and missing-file states.
* **Task 5.5:** Match preview volume using a playback gain from stored loudness. Never rewrite the audio file.
* **Done when:** I can go from launch to a filtered sample in my DAW without touching the mouse until the drag, and scrolling 50,000 rows stays smooth.

### Phase 6: Easy FL Studio Workflow

The app should feel like part of FL Studio without needing a plugin.

* **Task 6.1: Compact mode.** Add a small always-on-top window with search, results, and preview, opened by a configurable global hotkey. Check that the hotkey does not clash with FL Studio shortcuts.
* **Task 6.2: FL Studio folder.** Let me sync chosen collections to one normal folder, with a subfolder per collection. Add a short setup guide for adding it in FL Studio under **Options > File settings > Browser extra search folders**. Do not edit FL Studio's own settings files.
  * Copy files with readable names that include known BPM and key (`Dusty Loop - 90 BPM - Am.wav`).
  * Never automatically delete or rename a synced file, because saved FL Studio projects may point to it.
* **Task 6.3: Match my project.** Let me enter or tap the project BPM and choose a key. Preview loops time-stretched to that BPM, and offer a "fits my project" filter. Dragging still gives the original file unless I choose otherwise.
* **Task 6.4: Drag reliability.** Test drops onto the channel rack, playlist, and a sampler channel, with WAV, FLAC, and MP3 files, long paths, and non-English filenames. Always drag from a permanent location, never a temporary file. Record results in `docs/fl-studio.md`.
* **Task 6.5: Recently used.** Save a history of dragged samples, and allow adding them to a collection for credits.
* **Done when:** With FL Studio in front, I can press the hotkey, find a loop, hear it at my project's BPM, and drop it into the playlist in under 15 seconds. Synced collections also appear in FL Studio's Browser, and a saved project reopens with no missing samples.

### Phase 7: Open Sources & Credits

* **Task 7.1:** Define a small importer interface based on what the local importer already does.
* **Task 7.2:** Add an Archive.org importer limited to a hand-reviewed list of items. Uploader license labels can be wrong, so do not import from open searches.
* **Task 7.3:** Add Freesound only as Section 7 allows.
* **Task 7.4:** Export `credits.txt` for a collection, with full attribution for CC BY samples and a clear list of any with unknown licenses.
* **Done when:** Rejected licenses are covered by tests, and every imported file traces back to its source and license.

### Phase 8: Packaging & Polish

* **Task 8.1:** Package the Python backend with the Tauri app and make sure it shuts down with the app. PyTorch makes installers very large, so measure the size and evaluate ONNX Runtime first. Download model weights on first run with a progress bar and checksum.
* **Task 8.2:** Test install, upgrade (with database backup and migration), and uninstall on a clean machine.
* **Done when:** Someone without Python or Node can install the app and use it offline after the first model download.

### Phase 9 (optional, after v1): FL Studio Plugin

Start this only if Phase 6 still feels slow in daily use. It adds a C++ codebase to maintain.

* **Task 9.1: Prototype.** Build a minimal VST3 with JUCE that reads FL Studio's tempo and drags one WAV from the plugin window into the playlist. Stop if dragging is unreliable.
* **Task 9.2: Thin companion.** Search, preview, and drag using the desktop app's local API. The plugin holds no database, analysis, or ML code, and shows a clear message when the desktop app is not running.
* **Task 9.3: Tempo sync.** Send the project tempo to the app so loop previews match automatically.
* **Rules:** Never do network, file, or other blocking work on the audio thread. Confirm the JUCE license choice with me first.
* **Done when:** I can search, preview in time, and drag a sample in without leaving FL Studio, and closing the desktop app never freezes or crashes FL Studio.

### Later ideas (not planned yet)

Nothing here is approved for building. Each idea needs its own plan first.

**Other music programs.** The app is made for FL Studio first, but most of it works anywhere: search, preview, the hotkey, and dragging a file into another window.

* **Windows programs first** (Ableton Live, Reaper, Cubase, Studio One, Bitwig). Test dragging into each one, as in Task 6.4, before saying that it is supported. Collections are copied to a normal folder, which these programs can probably add to their own browsers. Check that per program.
* **Logic Pro** only runs on a Mac, so it needs a Mac version of the app first: other packaging, other drag-and-drop tests, a Mac to test on, and probably $99/year for Apple's Developer Program to let people install it without warnings.
* Reading a program's tempo automatically would need a plugin (Phase 9), and Logic Pro only loads Audio Units plugins, not VST3.

**A central library of pretagged sounds,** as Splice and FL Cloud have. People would find sounds without importing or tagging anything themselves.

* **Licenses are the first question.** We may only share sounds whose license allows redistribution: CC0, public domain and CC BY with credits (Section 7). Sounds from people's own folders never qualify. Uploads would also need rules, checks and a way to take sounds down.
* **Hosting is the second.** Tens of thousands of sounds are many gigabytes, and downloads cost money as soon as free limits run out. The $0 budget would need a new decision.
* **What it means for Python:** the tagging could run once, on our side, and the app would download the tags. The app still needs its own tagging for people's own folders, and the AI model for searching by description. It could only drop Python if those were given up or rebuilt.

## 9. Key Risks

| Risk | Response |
|---|---|
| Drag-and-drop fails in the DAW | Tested in Phase 0, before anything depends on it |
| Tags are not accurate enough | Phase 0 test, filename clues, confidence thresholds, easy corrections, `just eval` |
| A source forbids what we planned | `docs/sources.md` approved before any importer is written |
| Python + ML makes the app huge | Optional ML dependencies, ONNX evaluation, weights downloaded separately |
| Memory use grows with the library | Process in batches, and never load the whole audio library at once |
| Files are moved or deleted outside the app | Mark as `missing`, keep tags, and re-link by hash |

## 10. Starter Prompt to Paste Into Claude

> I am attaching `open_source_sample_library_master_plan.md`, the plan for a desktop, AI-tagged sample library. Read all of it, especially Sections 2 (Decisions), 3 (Engineering Standards), and 7 (Licensing).
>
> My answers to Section 2: **[confirm the defaults, or list changes]**. My computer: **[OS, CPU/GPU, RAM]**. My DAW: **[name and version]**.
>
> Do not write code yet. First reply with:
>
> 1. any contradictions, risks, or decisions you disagree with, and why;
> 2. questions that must be answered before Phase 0;
> 3. your step-by-step approach for Task 0.1, including what I need to test by hand.
>
> Wait for my approval before starting Task 0.1.

### Prompt for each later task

> Read `CLAUDE.md`, `docs/decisions.md`, and the relevant section of the master plan. Do **Task [X.Y]** only. Give me a short plan with the files you will change and the tests you will add, then wait for my approval. After that, implement it, run `just check`, open the PR, and stop.
