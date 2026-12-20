# Native views of saved files

A file in the workspace is the work: every app can open and edit it. An AI app's own artifact, document or page can show it natively, where people edit, highlight and comment the app's way. `scripts/asset_views.py` records each such view (app, link, the app's version, the file version it showed) and brings edits made there back through AURA's ordinary file save, which keeps the earlier version in the file's history and refuses to overwrite a change it hasn't seen. A view that is deleted or made private loses nothing.

AURA holds no app's sign-in. Each app publishes, reads and edits its own views with its own tools, so the routes below depend on what the app lets its tools do. Researched December 2026; apps change, so prefer what the app offers now.

| App | Native surface | Read and write from tools | Edits flow back | Notes |
|---|---|---|---|---|
| Claude (claude.ai, desktop, Claude Code desktop) | Artifacts: web pages with versions | `publish_files` / `edit_version` / `read_artifact` | Yes: compare `read_artifact`'s version with the recorded one | Comments anchor to a place on the page (`read_comments`); a thread sent to Claude is a request: apply it, then resolve it under Claude's rules. `watch` wakes only cloud sessions, so edits come back when a model next looks |
| Claude | Docs: rich documents with tabs, revisions and comments | The Claude Docs connector (`read`, `update`, `query` comments) | Yes: a doc's `rev` is its version; read `sinceRev` for what changed | Exports to Markdown, Word, PDF; history can be read back by revision |
| Google Antigravity | Artifacts: plans, task lists, walkthroughs, as Markdown in `~/.gemini/antigravity/brain/<conversation>/` with a `.metadata.json` version | Local files | Yes, and AURA sees edits itself: record the artifact's path as `--ref` | People comment on artifacts and the agent takes comments in; leave writing into Antigravity's folder to Antigravity |
| Codex (desktop and CLI) | Previews of ordinary files (documents, PDFs, spreadsheets) | The file itself | Nothing to sync: the file is the view | Revisions happen by asking in the thread |
| ChatGPT | Canvas, with version history and sharing | No official API or MCP access | One way: record the link; edits return when the person or a model brings the text back | |
| Hermes | Deliverables: files sent as attachments in Telegram, Slack and other chats | Outgoing only | One way | The file stays in the workspace; record where it was sent if useful |
| Pi, OMP | None beyond the terminal | — | — | Work on the file directly |

A surface several apps can reach (a Google Doc or Notion page through each app's connector) is the most widely editable view when people work across apps; record it the same way, with its revision as the version.

## Routes

- **Publish:** make the view with the app's own tool, then `asset_views.py <business> add --file <file> --app <app> --url <link> [--ref <its ID or local path>] [--version <its version>]`.
- **Check:** `status`. For a view on this computer it reports `edited_in_app` itself; for others, compare the app's current version with the recorded one. A newer one was edited there.
- **Bring back:** read the view, then `pulled --version <its version> [--note "what came back"]` with `--content-file`, or nothing for a local view. If the file changed too, merge the two and pull with `--merged --expected-revision <revision from status>` and the merged text. For a local view also pass `--expected-view-revision <current_view_revision from status>`. Use `--ref` or `--url` to distinguish views in the same app. If either side changed, compare again. The view then stays marked behind until the merge is published to it and recorded with `pushed`.
- **Republish:** publish the current file with the app's tool, then `pushed --version <its new version>`.
- **Gone:** `gone` marks a view unavailable; publish it again whenever wanted.

Sources: the artifact and Docs tools in Claude's own apps; [Antigravity artifacts](https://antigravity.google/docs/artifacts) and [implementation plans](https://antigravity.google/docs/implementation-plan); [Codex app features](https://developers.openai.com/codex/app/features); [ChatGPT canvas](https://help.openai.com/en/articles/9930697-what-is-the-canvas-feature-in-chatgpt); [Hermes deliverable mode](https://hermesagent.com/docs/user-guide/features/deliverable-mode).
