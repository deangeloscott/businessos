# Decisions

Choices that shape AURA, newest first, each with why. They were good calls when made and stay open to a better option; when the code and this list disagree, the code shows what is true today. Add a line when a choice would otherwise be re-argued or reversed by accident. See [how AURA is built](principles.md).

- **2026-12-11 · A collection's outline is a living page that runs keep current; structural changes stay suggestions.** Briefings went stale the day after they were written. Rewriting introductions keeps placements (a section sent without refs keeps them) and records when and why.
- **2026-12-11 · A thing has one home; other collections and findings point at it as `<collection id>/<result id>`.** No new record type: results already are things, and copies across fields drifted apart.
- **2026-12-11 · Finding kinds (`basics`, `open_question`) and cadence live in extensions and collection files,** for the same rollback reason as headlines.
- **2026-12-10 · Development memory lives in these docs.** Not in a separate workspace, so each fact has one home that every app and model reads.
- **2026-12-10 · Sources record what they repeat and how deeply they were read** (`original_reference`, `read_depth`). Copies of one press release or paper count as one source, and a field shows how much was read in depth. Counting saved links alone overstated how well supported findings were.
- **2026-12-10 · Fields count what was researched there apart from what was linked in.** A finding's first collection is the one it was researched for. Linked findings made unresearched fields look covered.
- **2026-12-10 · Saves outside the app's own folder name their workspace.** An earlier read-only lock pushed models to work around it and blocked real requests; the actual risk was AURA silently guessing where to save.
- **2026-12-10 · AURA's tools cover only what AURA owns:** map, search, open, save and collection, with gaps filled inside them. Files, the web, scheduling and memory stay the app's. Every tool definition costs every turn.
- **2026-12-10 · AURA rises with the apps.** AURA is present inside each app (skill and tools) and its own chat is a thin, faithful window. Matching each app's features in AURA's chat lagged behind the apps, while the memory role improves with them for free.
- **2026-12-10 · After an app updates itself, AURA checks it without sending a message.** A test reply would put chats in the person's app history and use their quota.
- **2026-12-10 · Dictation uses the browser's or app's own speech.** No downloaded speech models without asking first.
- **2026-12-08 · Finding headlines live in `extensions.businessos.title`.** A schema change blocks one-click rollback to the previous release.
- **2026-12-03 · Subscription is the default way a chat is paid; paid API fallback is an explicit opt-in.** People should see how the next message is paid without clutter.
- **2026-12-03 · Scheduled tasks run with full access by default and remove cleanly.** No one is there to approve, and an unanswered approval quietly stalls the work.
- **2026-11-24 · The shared guidance arrives with a chat's first message.** At the floor models it saved a turn (Haiku) and 19% of tokens (Luna) with the same answers.
- **2026-11-24 · Run receipts are retired from AI guidance.** Nothing read them back and they read like proof.
- **2026-11-20 · The floor: Claude Haiku, GPT-5.6 Luna and Gemini 4 Hydrogen at High effort** (Hydrogen added 2026-12-06). A known, widely available bar instead of chasing every small model; High effort costs little at this class and performs much better.
- **Schedules go to the app's own scheduler first, then the computer's**, so AURA leans on existing schedulers rather than running its own.
