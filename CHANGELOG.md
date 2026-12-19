# Changelog

## Unreleased
- **Work shown natively in your AI apps stays in step.** A file you keep in AURA can also be an artifact, canvas or published page in an AI app, where you edit it the app's own way. AURA records each of these as a view of the file: which app, the link and its version. Edits made there come back into the file, keeping the earlier version in its history, and if the file changed too, the two are merged rather than one overwriting the other. A view that's deleted or made private loses nothing, because the file is still the work. Views show under the file's location. It works with Claude's artifacts and Docs (comments left there are taken as requests) and with Antigravity's artifacts, whose edits AURA notices by itself because they're files on your computer; [native views](docs/native-views.md) says what each app allows.
- **A workspace a team shares.** Put a workspace in a folder your sync service already shares and everyone can work in it. When two people change the same thing before it syncs, AURA keeps using the original and reports the copy the sync service made, to settle without deleting anything. A change based on an older version can be refused instead of overwriting a newer one.
- **Credit names the person.** What someone makes, checks or rewords is credited to them beside the app ("Sam in Codex"), from the name in their profile, and a shared workspace's summary lists who works there.
- **Checks cast a wide net and follow the story.** A collection's map of where to look now covers the people and organizations themselves, research and data, releases, news and the community, and grows as runs find good places. Each check sweeps everything on it since the last check, plus open searches, follows a story from release to response, and reads what matters in full, working around PDFs and redirects. A source it couldn't read is named with the reason, and a finding resting on one stays a candidate. In testing on Haiku, GPT-5.6 Luna and Gemini 4 Hydrogen, all three caught a frontier release the earlier method had missed.
- **Scheduled checks use the latest method.** A scheduled check used to keep the instructions from the day it was made. It now uses AURA's current method each time it runs, keeping the task's own request.
- **Deadlines remind you.** Runs put deadlines, due dates and closing dates in AURA's deadline field, so they show in the bell, instead of leaving them in a note.
- **Keeping something current sets up its check.** When you ask an AI app to keep something current, such as competitors, grants or a research field, it makes a collection for it, with its map and how often to check, and sets up a check that runs with the app closed (`workspace_os_schedules.py create --collection <id>`). If you didn't ask, it offers to. Earlier, small models often saved a one-off note or a check that ended when the app closed.
- **The weekly digest reads the whole week.** A digest now reads every change since its last edition, not the first hundred, and does its own sweep for what the topics missed.
- **A correction adds to its own check.** A run that corrects its own coverage adds to that check rather than recording a second one, so a quiet correction no longer hides a busy run.
- **How deeply each source was read.** A collection's summary counts its sources read in full, in part, as an abstract or only on the surface, and a finding's evidence lists every source behind it with how deeply it was read, its quote and link.
- **The message hook only speaks on topic.** Claude Code's message hook now names saved findings only when a message shares distinctive words with them, so ordinary coding messages stay quiet. Its switch is no longer hidden under Details.
- **A second check in one click.** A collection's scheduled check offers **Add a second check by another model**, filled in with a different connected app.
- **Hermes chats continue after Stop and after a restart.** Continuing a Hermes chat after Stop failed with "invalid_params", and after AURA restarted it could fail to find the chat's model. Both now continue. Full access is turned back on for that chat only, never for Hermes as a whole.
- **Unfinished sweeps get finished.** When a scheduled check doesn't list some places on its own map as checked, AURA asks it once, in the same chat, to sweep them or say why not, and what it adds joins the same check. A check that covered everything is never asked.
- **Findings connect to each other.** A finding can link to the findings it builds on, extends, challenges or gives context to, in any collection, and its page shows **Connected findings** both ways ("Builds on", "Built on by"). Links to findings are no longer counted as evidence. During monthly upkeep a run hears which findings connect to nothing, and links them where it makes sense.
- **The whole topic, people included.** Asked for everything about a company, a check treats its people (founders, leadership, staff) as part of the topic, through public, professional sources. When you tell an AI what you care about or want to go deeper on, it adds that to the collection's purpose, where every later check reads it.
- **Schedules made in an app count.** A check set up in Codex, Hermes, Antigravity or Pi that carries a collection's ID shows on that collection as what keeps it current, as if it had been set up in AURA.
- **One way to watch.** `monitoring_status.py` now lists each collection, how often it's checked, its latest check and what keeps it current. Pausing a watch means pausing its scheduled task, and what it learned stays.
- **Codex scheduled checks without a model or effort run.** A Codex task set up without choosing them failed every time, because Codex refused an empty setting. It now uses Codex's own defaults.
- **A collection with no results says so.** When a check is saved to a collection that still holds nothing, the save's reply tells the AI to save each tracked thing as a result, so the page isn't left empty.
- **Why a Claude chat can't continue.** When Claude Code no longer has a chat's conversation, AURA now says so in plain words instead of "The host did not complete this request".
- **A collection is listed once.** An AI that tagged a brief or other file as the collection itself made the collection appear twice. That save is now refused with how to link the file instead.
- **Team keys by reference.** In Settings → API keys, a team can save where a key lives in its password manager (1Password, Bitwarden, Doppler, or AWS, Google or Azure secret stores) instead of the key. Each person's AI apps read it with their own sign-in, and a key that can't be read is left out with the reason (without the account name the password manager reports).

## 0.10.0 Alpha — 2026-12-13
- **Nothing is left pointing at a deleted AURA.** If you open a copy of AURA to try it and later delete it, the AURA you use takes back what pointed at the copy: the skill in your AI apps, and the sign-in entry when its workspace is gone too. A folder only counts as gone when its drive is connected, so an unplugged drive is never mistaken for a deleted folder.
- **Helpers save to the workspace they run in.** When an AI app runs one of AURA's helpers inside a workspace folder without saying which workspace, the helper now uses that folder. Earlier it fell back to AURA's own folder, so a small model that skipped the setting could save somewhere unexpected.
- **A second model checks what was saved.** A new recipe shows how to have a different AI app check saved findings against their sources, and when to stop.
- **Your AI apps see everything you keep.** The AURA skill in your AI apps used to name only your five biggest collections, so a question on any other topic looked like general knowledge. It now names every collection you keep, in your own order, and gets more general instead of dropping topics when there are too many to fit. It also says why saved knowledge helps: it is researched, sourced and dated, often newer than the app's own training. Requests that only mention a topic in passing still leave it alone. The same applies to the line describing other workspaces you may read.
- **Corrections reach the headline.** When a finding's wording changes, the save now names its headline and the overview sections that cite it, so the AI can bring them in line in the same step. Earlier, a corrected finding could keep a headline that still said the old thing.
- **Who changed the wording, and when.** A finding now records which app or chat last reworded it, and AURA notes its own time beside each check, so a correction is never credited to whoever checked the earlier text. The finding's page shows "Reworded … by …".
- **Scheduled runs don't end with a question.** A scheduled run is told that nobody can answer during it, so it decides what is safe and within the task itself and reports anything it left as left, not as a question.
- **A copied workspace saves to itself.** The note AURA keeps in a workspace for your AI apps now names "the project folder that holds this file" instead of a written path, so an AI opened in a copied or moved workspace saves there, not into the original. Scheduled runs also update that note before they start, not only after.
- **A collection's overview stays current.** The overview and section introductions at the top of a collection are its readable page, and each scheduled run now keeps them up to date when what it found changes what a section explains, saying when and why it changed. Earlier, the page stayed as first written unless you edited it. Rewriting an introduction never empties a section.
- **How often to check it, and why.** A collection can say how often it should be checked (daily to yearly) and why, for example "weekly: new releases arrive every week". When a topic speeds up or quiets down, the run changes the advice with its reason, and the earlier advice stays visible. If the scheduled task behind it runs at a very different pace, the collection says so, with **Change in chat**.
- **Every three months.** Scheduled tasks on the computer's own scheduler can now repeat every three months (January, April, July and October), for topics that change slowly.
- **One home for each thing.** A paper, model, competitor or anything else kept in one collection can appear in another's overview without being copied, so its details never drift apart. Opening it shows **What we know about it** and **Also appears in**.
- **Kinds of findings.** A finding can be marked **Basics** (a settled concept to learn first) or **Open question** (an unresolved question or forecast, with a date to see how it turned out), beside the default current state. So a topic can cover what was, what is and what is coming.
- **Projects can have an overview too.** A project can group its collections into sections in reading order. Its page then leads with them, each with its findings, results and how often it's checked, and AIs see the project in the same order.
- **New collections start with a foundation.** The first run of a new collection builds its base: the works worth reading, the basics, the current state, open questions, an overview and how often to check it. It saves each part as it goes, so a run cut short by a usage limit keeps what it finished and the next run continues from there.
- **Collections can grow for years.** Results closed or replaced more than a year ago, and checks beyond the 50 most recent, move into yearly archive files beside the collection instead of being dropped. An archived result still opens from links to it.
- **Edit a project's overview by hand.** **Edit overview** (or **Arrange in sections**) on a project page groups its collections into named sections in your order.
- **No empty business folders.** A new workspace no longer starts with empty folders for brand, offers, competitors and the like; each appears when something of that kind is saved.
- **Run working files stay out of the way.** Scheduled runs keep their scripts, downloads and ledgers in the workspace's `runtime/work` folder, so a project's files show what people read.
- **See who checked a finding.** When a finding is rechecked, AURA notes which app did it, so a finding can read "Reviewed Dec 12 by Codex" beside where it was made. Each collection's monthly upkeep now rechecks a few findings against their saved quotes, favouring ones no other app has checked: a model reviewing its own kind of writing tends to miss its overreach, and in testing another app's check caught errors the writer had passed.
- **Work is credited to the app that did it.** Codex started from a Claude Code terminal used to save its work as Claude Code's, because it inherited Claude Code's session. AURA's tools now ask the app that connects to them who it is, and credit only that app. Work Codex does directly, through AURA's scripts, is now credited to its Codex session too; when two apps' sessions are both present and AURA can't tell which is working, it names neither rather than guess.
- **A correction says where else to look.** Saving a changed finding lists the other findings and results that rest on the same sources, so an AI can correct the same fact everywhere it appears.
- **Scheduled runs wait out a plan limit.** A run stopped by a plan limit waits for the limit to reset and goes again, for up to six hours, instead of waiting for its next scheduled time. A longer limit, such as a weekly one, still rings the bell.
- **Findings stay short.** A recheck may tighten a finding's wording as well as qualify it, so findings don't grow with every check.
- **Corrections read as plain facts.** When a run corrects a finding, the finding now simply says what is true, as if written fresh; what the old wording got wrong is kept with the evidence for the correction, not in the finding's text.
- **Words that fit any workspace.** A few places that said "your business" now say "workspace" or "your work", since AURA also holds research libraries and other kinds of work.

## 0.9.0 Alpha — 2026-12-08
Your AI finds and uses what you already know, topics read like a guide, and AURA reaches the AI apps you use everywhere.

- **Use AURA in your AI apps everywhere.** **AI apps** has a new section to add AURA as a skill in Claude Code, Codex, Pi, OMP, Hermes or Antigravity, and remove it again. The skill goes in the app's own personal skills, names your topics from workspaces that allow reading, and AURA keeps it current, so a question about your work or a topic you keep knowledge on is recognised from any folder, not only in AURA or the workspace. The app decides when to use it. For Claude Code you can also turn on its message hook: when a message clearly shares words with saved findings, it names up to four with their dates, and says nothing otherwise. AURA only ever adds or removes its own entries, never a skill or hook it didn't write. The bundled skill now covers saved research and knowledge, not only business work, and setup uses the same command (`workspace_everywhere.py add --app <app>`).
- **Your AI finds what you already know.** Each chat's first message now says briefly what the workspace holds (its collections and what they contain, and what each workspace it may read covers), and a message that clearly shares words with saved findings, decisions or files names up to four of them by headline. One lookup, `workspace_context.py search`, finds anything saved: findings, decisions, facts, collections and their results, files, methods, readable workspaces, and past chats (last, as what an AI said before rather than checked knowledge). Each named finding shows its status and the day it was last checked, so the AI can judge whether it's current enough. The same map is kept in the workspace's instruction files (CLAUDE.md, AGENTS.md), so Claude Code, Codex, Pi, OMP or Hermes used directly, outside AURA, see it too; AURA refreshes it when it opens and after chats and scheduled runs, and a chat through AURA doesn't repeat it when the app already has it. It's a starting point, not a limit: the AI still searches the web when a question needs more. In testing, a question about a topic, such as a map of a field or how much to trust benchmarks, had often been answered from the web while the library held the answer.
- **Findings have headlines, and topics have an outline.** A finding can carry a one-line title, shown wherever findings are listed, with the full statement underneath. A collection can keep an outline: a short overview and a few sections in reading order, each with a short introduction that explains the basics, holding its findings and results. Your AI suggests one; you can rename, reorder, add or remove sections in **Edit collection**, and move a finding between sections from the finding itself. Research runs place new findings and results in it.
- **Knowledge is organized by your topics.** Findings kept in a collection appear under it, grouped by project; business categories only hold the rest. **Your aura** and Knowledge now agree.
- **No dead ends.** A finding shows where it sits, the other findings in its section, and the findings and results that rest on the same sources, where a correction may also belong. Documents written for a collection, such as a foundations briefing, open from it.
- **Weekly checks count what really changed.** A check now counts findings that are new or whose statement, status or evidence changed, so a week that moved what you know never looks quiet, and a new headline doesn't count. An edit that checked nothing (a placement, a quiet correction) no longer replaces the latest real check, and the check line says places and pages separately ("7 of 11 sources · 48 pages read").
- **Runs keep one fact in one place.** A watch run sees the headlines of related findings elsewhere in the project before writing a new one, learns that updating a result keeps what it leaves out, sets a fact that depends on a future date to be rechecked on that date, and is reminded that a correction reaches every place the fact appears. Each source shows when it was last checked, so runs can rotate through them.
- **Smaller fixes.** Evidence notes are labelled "Evidence note" and findings "Finding" everywhere. Search matches simple word forms ("benchmarks" finds "benchmark") and searches inside files as you type, with no box to tick. A chat that creates a project is filed in it. Claude Code no longer rereads AURA's guidance when it already has it. Welcome and Knowledge wording fits any workspace, not only a business.
- **Each reply's steps sit inside it.** While AURA works, its steps (thinking, tools, delegated work) appear just above the reply being written, newest one open, and the chat stays at the bottom as they arrive. When the reply finishes they fold into **Show steps** at the top of that reply, so you no longer scroll between a conversation at the top and its activity at the bottom. **Full** opens every step with its text; thinking summaries show a one-line preview.
- **Scroll the chat from anywhere beside it.** On a wide window the blank space either side of the conversation scrolls it too, instead of only the column in the middle.
- **See what Claude was thinking.** Claude Code chats in AURA now ask for a summary of Claude's thinking, as Claude's own app shows it, so **Thinking** steps in a chat's activity open like the others. Older Claude Code versions without this option are left as they were. Codex chats ask for Codex's reasoning summaries too (unless you chose a summary setting in Codex). Hermes chats show Hermes's reasoning when Hermes is set to send it (display.show_reasoning), instead of its status line or a preview of its reply.
- **No more scrolling into empty space below a chat.** In long conversations the page could scroll far past the chat into a blank area; only the conversation scrolls now.
- **See what each AI app is actually set to.** Each card in **AI apps** shows the app's real permission setting (for example "Full access (app setting)"), read from Claude Code's and Codex's settings and OMP's and Hermes's own config; Pi says it acts without asking. **Auto review** is now offered for Claude Code: it approves safe actions itself and asks about risky ones.
- **The chat shows where things changed.** Changing a chat's model or permissions adds one quiet line in the conversation at that point, so later you can see why it behaved differently.
- **Icons sit centred.** The sidebar's collapse and usage buttons and the close buttons on panels were a pixel or two off; every icon-only button is now centred.
- **Permissions say what "Use AI app settings" means.** For Claude Code and Codex the panel shows the app's own current setting (for example "Claude Code is set to Ask for approval"), read from the app's settings; for apps that report their mode, that mode. Choosing **Full access** while any app's chat is waiting on an approval lets it through. The approval option for remembering a choice now reads "Approve and don't ask again for this", and the shield beside the model sits centred.
- **Fewer approval prompts in Claude Code chats.** AURA's own helper commands now run without asking when Claude Code uses PowerShell (as it does on Windows), and when AURA runs windowless from the Start menu; AI apps are now given the ordinary `python.exe` for helpers. Choosing **Full access** for a running Claude Code chat applies at once and lets through the approval it's waiting on; other apps take a permission change from your next message, and the panel says which.
- **Starring a model no longer hides the rest.** The model picker in the message box opens on your favorites when you have some, and **Show all models** / **Show favorites** switch between them; starring or unstarring keeps the list you're looking at.
- **A bigger message box when you want one.** Drag it much taller (up to most of the window) to see more of what you're writing; the page scrolls instead of cutting off what's below it.
- **Research points you to what's next.** A research watch's report can now suggest a related area worth following (a neighbouring idea, a new kind of source, a question the findings raise) as a possible new watch, without starting it. In research chats your AI also helps you see how findings connect and where to go next, which matters most in fields you're new to.
- **Running `main` updates like a release.** A Git copy of AURA shows the branch and commit it runs in **Settings → Startup & updates**, checks hourly for newer commits, and offers **Update now** (or updates by itself when idle, if you choose). It takes them while AURA restarts, never under a running AURA. A copy with changes of its own is left to Git.
- **Clear notifications.** Each notice in Activity has an **×**, and **Clear all** empties the list. A notice for something still waiting on you stays until it's handled. Notices also say what they are (Sign in needed, App update, New in your app, Saved), instead of most reading "Reply ready".
- **Changing your mind about a second Codex account no longer signs you out.** Codex's own sign-in removes the current account as it starts. If you cancel, close the browser, leave it unfinished for ten minutes or close AURA, AURA now puts your account back. While Codex is signed out, the Accounts page offers **Sign in** and your saved accounts instead of a dead end, and it shows the account Codex is using.
- **Accounts look the same for every app.** One **Add account** button each. Hermes's opens its own account menu, so any provider Hermes supports can be added, not only Claude and ChatGPT. Antigravity, which holds one account at a time, keeps **Switch account**, and shows **Sign in** when it's signed out.
- **Connecting an app in AI apps happens on its card.** **Connect** checks the app and shows it ready, with its own default model, without a setup window. It no longer switches your chat to that app or starts a new chat; choose an app for a chat in the message box. Changing an app's models there doesn't switch your chat either.
- **API keys ask before removing a key,** and say when saving one would replace the key you already saved.

## 0.8.1 Alpha — 2026-12-06
Sign-in notices for your AI apps, research questions that find research help, and Antigravity working like the other apps.

- **AURA tells you when an AI app needs signing in again.** Claude Code's own sign-in lasts about four weeks; a few days before it ends, the Accounts page and a notice say when, with **Sign in again**. While AURA is open it checks each hour whether Claude Code, Codex or Antigravity is signed out, and says so once in the bell, and on your phone if you use that, so you can sign in before their scheduled tasks run. The notice opens that app's sign-in.
- **Research questions find research help.** Asking AURA to review the evidence on a question, check whether a claim holds up or compare options now points the AI to AURA's research methods, instead of customer or grant suggestions. Research starters use what AURA already knows instead of asking again, and quick answers skip formal-review paperwork. Opening a method is faster, and a check that looked at no sources no longer says "Checked".
- **Antigravity works like the other apps.** Its 5-hour and weekly plan limits show in the plan gauge, Usage & spend and the AI apps card. Its chats now count their tokens. **Sign in** and **Switch account** open Antigravity's own Google sign-in in your browser, where you choose the account; it finishes by itself, with no code to copy. AURA never switches it automatically, because Google's terms don't say that's allowed. **Google Gemini API** runs an Antigravity chat or task on your Gemini key, and it can be the paid fallback when a plan runs out. It can't stop to ask for approval, so those chats use Auto review or Full access.
- **A warning when Pi or OMP is signed in with an Antigravity account**, which Google's terms don't allow outside Antigravity. Use a Gemini API key there instead.

## 0.8.0 Alpha — 2026-12-04
How each message is paid, money safety, scheduled tasks you can trust unattended, and search that reads inside documents.

**Knowing what you pay with**
- **The message box says how a message is paid.** It reads app · model · effort · Subscription, API or Local, with the model's real name (once Claude Code replies, "Default (recommended)" shows the model it chose, such as "Default (Opus 5.5)"). The model picker gives the full name (Anthropic API, OpenRouter API) and can show only subscription, API or local models, next to the company filter.
- **A saved Anthropic key no longer bills your Claude chats.** Every saved key still goes to the AI apps AURA starts, for the AI and its tools (image, video and voice services included). Claude Code, the one app that would quietly bill its own requests to a key instead of your subscription, gets the Anthropic key only when you choose **Anthropic API** for a chat, as its default, or for a scheduled task. Pi, OMP and Hermes name the provider in each model, and Codex and Antigravity keep their own sign-in.
- **No surprise bills.** If Claude Code is set up (outside AURA) to use an API key on a subscription chat, AURA stops the message and says so. If Codex's sign-in changed since a model was chosen, AURA says how the message would now be paid instead of sending it.
- **When an API account runs out, AURA names it and links where to fix it.** A chat whose pay-per-use account has no credits or hit a spending limit set with the provider says which account and links to it; scheduled runs say the same. For tool services (fal.ai, Kie AI, Higgsfield, ElevenLabs and the rest) AURA gives the AI each one's account page, so it does the same.
- **Budgets and early warnings.** The monthly budget in Usage & spend now covers scheduled tasks too. The message box reads "API · budget reached" once it's used up, usage alerts warn when an OpenRouter key is nearly at its limit, and Settings → API keys links each key's account, since only the provider can stop spending outright.
- **One place to choose what happens when a plan runs out.** Accounts & plan limits has **Then continue with**: another connected app, or Claude Code on your Anthropic API key, each labelled with how it's paid. The plan-limit bar suggests one next step from your settings and keeps the rest under Other options. With Automatically, a paid choice stops at your monthly budget. A continued chat can read any earlier message of the original conversation.

**Scheduled tasks**
- **New tasks run with full access.** Nobody is there to approve anything while a task runs. You can still choose a narrower setting; the form says what that means.
- **A run that fails or needs attention rings the bell once** (and reaches your phone with phone notices on), and opens the task with what happened. If Claude Code turned down actions that needed approval, the run says which and how to fix it instead of reporting success. Tasks made in 0.7.9 or 0.7.10 keep the permission they were given; if one shows "needs attention" for blocked actions, choose Full access in its settings.
- **Paid tasks can have a monthly budget,** and every paid task pauses for the rest of the month once the Usage & spend budget is reached. Budgets use the cost each app reports with a run (Claude Code, Pi and OMP do; Codex doesn't, so the form suggests a limit on your OpenAI project).
- **Scheduled Codex tasks can use your OpenAI API key** for their own runs, while Codex's sign-in, shared by every chat, stays on your ChatGPT plan. A Codex task on the plan uses whichever Codex account is active when it runs, and says so.
- **Scheduled work counts everywhere.** Runs appear in Usage & spend as their own group, count toward budgets, and show in Your aura with the project or collection their task is tied to. They're recorded with the task, not as chats, so nothing is counted twice, and a removed task's usage stays.

**Finding things**
- **Search reads inside documents:** PDFs (by page), Word, Excel and PowerPoint files (including their title, author and keywords), and older Windows text files. PDF text is read with pypdf, now bundled with AURA. Searching a large linked folder takes fewer, longer steps: about 3 seconds for 20,000 notes opened before.
- **Ask your AI to find it.** Search matches words; when it doesn't find what you meant, **Ask your AI to find this** starts a chat with your words, and your AI searches by meaning.
- **Faster Files, Library and Search.** The file list reuses records it has already read, Library keeps its list while refreshing, and Search shows chats and files without waiting for the Library.
- **Recommended tools & services in Settings,** showing the parts of the tools guide meant for people, with a link to the whole guide. Quoted lines show as quotes in replies and guides.

## 0.7.10 Alpha — 2026-12-02
- **Search inside saved files.** Search and Files can find words in readable workspace text documents and linked folders, show the matching line, and open the original. The same lookup is available to AI apps through the workspace CLI.
- **Find what replaced a finding.** Older results link to the current finding and show its status. Competing replacements stay visible.
- **Read shared workspace knowledge in Search.** Workspaces that allow reading can appear by name in Search and open in a read-only preview.

From turning on Start AURA when I sign in on 0.7.9:
- **Startup choices say why they didn't save.** On Windows, AURA makes the sign-in and Start menu shortcuts through Windows PowerShell. When PowerShell isn't responding, the choice used to switch back with a general error. It now says PowerShell isn't responding and that restarting Windows usually fixes it.
- **Startup choices save independently.** Changing the app shortcut only saves that choice. Changing sign-in startup, or switching workspaces with it enabled, uses the user's AURA folder and its own Python.
- **Updates keep the sign-in shortcut pointing at your AURA folder.** The original launcher follows the current version during an update. Settings checks against that launcher so it can tell you accurately what opens at sign-in.
- **Accounts opens sooner.** Checking whether Pi can switch accounts waits 10 seconds at most instead of a minute.
- The message after an update that couldn't change starting at sign-in says to turn it off and on again, since Startup no longer has a Save button.
- **Settings shows what was saved.** Update, plan-limit, and phone settings go back to the last saved choice if a change fails. Appearance previews clear when you leave Personalization. A slow Share or import load no longer takes you out of the setting you opened next.
- **Restore and move reuse workspace setup directly.** AURA uses the same setup for either copy. Restoring a backup leaves the current workspace open.

## 0.7.9 Alpha — 2026-11-30
- **Scheduled changes are confirmed.** AURA checks with the computer’s scheduler before saving a new time, pause or resume. If a change fails, AURA tries to restore the previous schedule and says when it can’t confirm the result.
- **New tasks use your app permissions.** AURA uses the app setting you chose, including full access. You can choose a different setting for a task. Existing tasks keep their saved permissions.
- **Saved files are credited to the right chat.** Confirmed outputs show where they landed. Other files are still available in Files.
- **Find saved work by its title or filename.** Search also shows which findings are challenged or need review and offers a file or folder picker when it finds no match. Opening an existing workspace puts the folder picker up front.
- **World opens from saved work.** It can show your goals, findings and collections while task status loads separately.

From the first upgrade of a long-used workspace on a Mac (0.1.6 to 0.7.8, done by an AI from `SETUP-WITH-AI.md`):
- **Upgrades back up older workspaces.** Before this version first saves in records an earlier one kept, AURA keeps a verified backup in its settings folder. Workspaces from before AURA recorded their format (anything before 0.7.6 never opened in the app since) were skipped, and upgrades done by an AI through `setup.py` never made one; both now do. Setup also sets aside knowledge pages earlier versions left to go stale, as opening the app does.
- **Readiness follows the same rule as saving.** Records an earlier AURA accepted but today's checks reject no longer make the readiness check say "not ready": they're reported (`older_problems`) and shown on Home as "N saved records need fixing", to fix with the person rather than in the middle of setup. The message for an Observation whose source can't be verified no longer suggests a status Observations don't have.
- **A leftover workspace setting is named, not followed.** When `BUSINESSOS_WORKSPACE` points at a folder that no longer exists, listing organizations says so instead of returning an empty list, and setup stops rather than start an empty copy of a business this AURA's own workspace already holds. Pointing it at a new folder on purpose still starts a workspace there.
- **Finding the workspace to upgrade.** The upgrade steps start from `workspace_catalog.py`, which works when the old AURA folder is gone, and show how to try a copy without changing which workspace AURA uses.
- **Saved files follow a moved workspace.** A file an AI saves inside the workspace is kept relative to it, even when the AI gave its full path. The workspace also notes where it was last opened, so when it turns up somewhere new (moved in Finder or Explorer, synced, or opened on another computer, Mac paths on Windows included), full paths an earlier version saved are made relative and the files open again. Files kept outside the workspace keep their full paths.
- **Home marks missing files.** "Pick up where you left off" shows a saved result whose file has moved as "File missing · Reconnect in Files", as Files does.
- Downloads no longer include this repository's development preview settings (`.claude/`).

From using 0.7.8 after updating from 0.7.6:
- **No command window after an update.** The first restart after an update could open AURA in a command window that said to keep it open, and closing it closed AURA. A restart now stays in the background, as every other start does.
- **Restarting shows what's happening.** The restart screen says when AURA is closing, starting and reopening your workspace, with the seconds passed, and waits as long as an update's restart does.
- **Updates show each step.** Instead of one "Verifying and preparing", Updates names each step (checking your current version, the download, unpacking, copying the parts you already have, checking the new version, making sure it opens), with a bar where a step goes through many files.
- **Startup choices save when you tick them.** "Start AURA when I sign in" and the shortcut no longer need a separate Save, which was easy to miss.
- **Add account works the same for every app.** Settings → Accounts & plan limits has one **Add account** per app, which runs that app's own sign-in in your browser and keeps the account. For Claude Code, AURA runs `claude setup-token` and saves the long-lived sign-in it prints, so there's no token to copy or paste; it shows the account's email when Claude Code reports it, offers **Sign in again** before the sign-in's year runs out, and adding an account already saved renews it. Codex keeps the account in use before adding another, and the new one appears when you come back. Pi's first Add account installs pi-multi-account (after asking) and opens Pi at /login. Hermes adds a Claude or ChatGPT account to its pool. Accounts are named by their email, and "In use" no longer starts with a stray dot.
- **Choosing a Claude account.** Claude Code's own sign-in is listed as an account, with its email. **Use** on a Claude account makes it the one new chats start on, and **Switch** on a chat's plan gauge lists the other accounts and moves just that chat (for Codex, the whole app). Switch used to open the Accounts page, which had no way to choose a Claude account.
- **Antigravity stays on one account.** Google's Antigravity FAQ says automating account rotation isn't supported on consumer plans, so AURA doesn't switch Antigravity accounts; its card says how to change account in Antigravity itself.

## 0.7.8 Alpha — 2026-11-29
- **Every model your AI app can use.** OMP's model list in AURA now comes from OMP's own full list (`omp models`), not its quick-switch filter, so signing OMP in to Claude, ChatGPT or any provider brings its models straight in. Narrow the list with favorites and providers in AURA, as with every app. The "Show Claude models" button and AURA's edits to OMP's filter are gone.
- **Scheduled tasks set up in a chat no longer stop for approval.** AURA's own schedule helper runs without an approval box, like its other helpers; removing every task still asks.
- **New scheduled tasks show their next run straight away**, and keep the app's own name for their model.
- **Steadier panels and dialogs.** Panels are told apart by what they show rather than their title, so two tasks with the same name, or a renamed one, no longer confuse Back or refresh. Panels and confirmations close through the browser's own dialog events, and Remove from this computer asks with the same confirmation as everything else.
- **Each app's limit, one way.** Where AURA headlines an app's plan, it shows the limit closest to running out, in AI apps and in the world alike.
- **Library lines as written.** Each item's line is the first sentence of its description, without AURA rewording it.
- **Update step timings** move from Startup & updates to the support report.
- **For maintainers: one description of each AI app.** Names, commands, sign-ins, updates, resume, folders and session logs live in `scripts/workspace_apps.py`, read by the server and the interface. App-update watching, phone messages and connected-service checks moved from the main server class into their own modules.

## 0.7.7 Alpha — 2026-11-29
- **Your shortcut stays on your AURA.** Opening a copy of AURA checked out with Git, to try a change, no longer moves the Start menu shortcut, sign-in start or scheduled tasks onto it while your own AURA folder is still there. A shortcut made after an update points at your AURA folder rather than a kept earlier version.
- **Windows asks once, not every time.** Windows showed "Windows protected your PC" each time AURA was opened from the Start menu, because the download isn't code-signed yet. After the first approval, AURA now removes Windows' "downloaded" mark from just the files Windows checks when opening it (its Python and Open AURA), as installing an app would.
- **Back always goes one step.** Opening something from inside the side panel keeps your place: ← at the top left, Escape or the browser's Back returns to exactly where you were (Settings → Your workspaces → Bring existing work together, and back). Every Settings page now has a way back; Startup & updates no longer changes the page's address.
- **Settings in five sections.** Your AI, Workspaces, Backups & history, You, and AURA, with plainer names: Accounts & plan limits, API keys, Your workspaces, Feedback & help. The two switches about what Usage reads moved into Usage & spend.
- **Switch workspaces in one step.** The workspace menu at the top of the sidebar lists every workspace AURA found on this computer, examples grouped apart, plus New workspace and Manage workspaces. Your workspaces starts with New workspace; the rare actions (open from a folder, move, bring work together, recovery) sit under More, and missing folders are folded away.
- **Your Claude or ChatGPT plan in OMP, Hermes and Pi.** The model picker lists an app's models even before you've starred any. For apps that sign in to model providers themselves, the picker, the setup's model step and the AI apps card say which plans the app already has models from and offer the rest: **Sign in to Claude** and **Sign in to ChatGPT** run OMP's or Hermes's own sign-in for that plan, **Other providers…** opens the app's full list, and Pi opens with a note to type /login. When the sign-in closes, AURA returns to where you were with the new models listed. API key links show only for apps that use them.
- **Setup knows if you're signed in.** Claude Code and Codex report their own sign-in, so setup says "Signed in and ready" or offers to sign in, instead of "App found. Try a request to confirm access". A send without an AI connected opens the connect step, not the welcome again, and the welcome no longer asks you to choose the workspace you just named.
- **Plainer, calmer screens.** Search opens on your recent things; the whole Library joins once you type. Tables in replies and file previews show as tables. Passed deadlines say so. The usage ring shows its percentage, so it no longer looks like a loading spinner. A long silence from your AI says it may be thinking or retrying a connection. Archiving a chat offers Undo, and a new project becomes where your next chat goes. Library playbooks lead with an example request. Home reads "your workspace" and offers a research start for research workspaces. "Add a chat from another app" lists this workspace's chats first. The workspace menu shows keyboard focus.
- **AI apps on one page.** Settings → Your AI → AI apps shows a card for every AI app on this computer: whether it's signed in, its plan and limits, permissions and version, with its Models, Permissions, Sign in, Update or Connect beside it.
- **Unread means unread.** A reply that arrives while you're looking at its chat, or a chat you open, no longer counts as unread, and several replies from one chat show as one line in Activity.
- **Less machinery on screen.** The line under a reply shows its cost (when there is one) instead of token counts, which move to hover and Usage. Model rows name the provider instead of a raw model ID. Workspace locations show their last two folders, with the full path on hover. Usage's Cache & context section starts folded.
- **Quieter first minutes.** Before a workspace exists, the sidebar places say "Create a workspace first" instead of doing nothing. "Help me get started" shows as your message rather than the instructions behind it. The setup model list hides a provider filter with only one choice and, like the chat box, lists models before any are starred.
- **AURA's own confirmations.** Deleting a scheduled task, removing an account or recovery copy, unlinking, catching up a chat, installing a Pi extension and closing a running terminal now ask in AURA's style, with a button that names the action.
- **Usage says why a limit isn't shown.** Claude Code reports its plan limits with each reply, so after AURA restarts its card now says "Limits show after your next Claude Code reply" instead of "Limits unavailable".
- **Terminals open where you can use them.** A button inside a panel or dialog that opens a terminal (a sign-in, an app update) closes the panel first, so the terminal isn't stuck behind it.
- **Scheduled tasks show what just happened.** Pausing, resuming or changing a task updates its open panel straight away, a deleted task's panel closes, and a finished action no longer shows a stray Stop. Task models show their names (Haiku, not haiku).
- **The message box names the model it uses.** Opening a chat could leave the previous model's name showing beside a different model; the name now always matches.
- **Plainer Library list.** Each item's line is the first sentence of its description without the qualifications written for an AI ("…without…", "Use when the user…"); the full description is on the item.
- **Clearer names.** Two workspaces with the same name show which folder each is in. Chats started from AURA's buttons are named by the button's words, not the instructions behind them, including chats named that way before.
- **Less in the message box.** The refresh icon is gone: AURA already re-reads a chat from its app when you open it, return to the window or close its terminal, and Refresh from app stays in the chat's details.
- **Usage no longer contradicts itself.** An account with limits from one app no longer also says "Limits not reported" because another app didn't report them.
- **A plan that stopped working, or is hidden, says so.** OMP reports sign-ins that no longer work (for example a ChatGPT sign-in whose token was refreshed elsewhere) and models left out by its own model filter. AURA now shows "OMP's ChatGPT sign-in stopped working" with **Sign in to ChatGPT again**, and for a plan that's signed in but filtered out, **Show Claude models**, which adds it to OMP's filter with OMP's own `omp config`.
- **Scheduled tasks are set up directly.** The Add scheduled task form chooses when it repeats (every hour, day, week or month, the day and the time) instead of free text, so AURA creates the task itself, on the computer's scheduler or in Hermes, with no chat and no approval prompts. The form says these tasks run without stopping to ask for approval. Apps that keep their own schedules still set theirs up in a chat.
- **Remove a workspace from the list.** Each workspace in Your workspaces, including ones AURA can't find, has **Remove**, which takes it off the list and leaves its folder alone; opening it again brings it back.

## 0.7.6 Alpha — 2026-11-26
- **One AURA folder after an update.** The folder you open AURA from is brought to the new version, so it no longer shows an old version beside the one running, and AI apps working in it get current guidance and helpers. The previous version is still kept for going back, and update copies nothing needs are cleared instead of adding about 90 MB per update. A folder you've added your own files to is left alone, with a note in Settings.
- **Updates no longer stop at a new record format.** A version that saves records differently backs up each workspace before it first saves there, so you don't have to back up by hand and follow release notes. If that backup can't be made, Home says so.
- **What a chat made, listed after it.** Files that appear in the chat's output folder show with **Open file** and **Show folder**, whether or not the AI recorded them.
- **Dollar amounts that survive the shell.** In double quotes, a shell drops `$` and the digit after it, so a note saying "$412,000" was saved as "12,000". The attention and archive helpers now show back the text they saved and point out an amount with no currency sign, and at the model floor Haiku then re-ran the command correctly.
- **You can see when AURA is working.** A button whose work takes more than a moment shows it and can't be pressed twice, and slow steps say what's happening: creating your workspace, connecting to your AI, looking for AI apps, finding models, setting up a task, opening a workspace. Adding files shows which one is being added. A finished Claude Code reply no longer shows "Background work is running" when nothing is.
- **Fewer slips with long Claude Code chats and Windows paths.** AURA's guidance is passed again whenever a Claude Code chat continues, so it returns after a long chat is compacted. Updates unpack into shorter folders and a few very long recipe file names are shorter, so updates work on Windows computers without long paths turned on.
- **The download's security prompts explained.** The start guide, download guide and AI setup guide say what to do when Windows shows "Windows protected your PC" or macOS asks for approval, because the download isn't code-signed yet.
- **One step to prepare a release.** `python scripts/set_version.py X.Y.Z` sets the version everywhere it appears and dates the changelog.
- **Smaller fixes.** The Start menu shortcut opens AURA without a command window and says on screen if AURA can't start. Scheduled runs are named after their task in the AI app's own chat history. Updates ask for free space in proportion to their size instead of 4 GB. Remove from this computer also removes the earlier versions AURA keeps and names its settings folder. The update panel no longer offers a restart notice while an update is being prepared.

## 0.7.5 Alpha — 2026-11-25

- **One place to find work.** Drop or add files in Files to save them in the current project or workspace. Finished chats show saved artifacts with **Open file** and **Show folder**.
- **Readable native chats.** The first message leads with your request. Supported native naming and instruction options keep titles useful while retaining the original session for resume.
- **Faster releases.** GitHub builds and checks the shared app once, then adds and verifies each platform's runtime in parallel.

## 0.7.4 Alpha — 2026-11-25

- **Clearer, smaller updates.** Settings shows download progress, what is holding up a restart, the outcome, and the time spent in each phase. A matching installed Python runtime can be reused for a smaller download.
- **Smoother setup.** Choose where a new workspace goes, see when the selected AI app needs sign-in, and get to the AI connection directly from a scheduled task draft.

## 0.7.3 Alpha — 2026-11-25

- **A clear message when your AI app isn't signed in.** Claude Code's "Not logged in" showed as "could not complete this request" plus "This chat was interrupted · Continue chat". It now says to sign in, with **Sign in in terminal**, and a request that ended with an explained problem is no longer called interrupted.
- **No window to keep open.** Opening AURA left a command window that had to stay open the whole time; closing it closed AURA without warning. **Open AURA** now starts AURA in the background, as starting at sign-in already did, opens it in your browser, and its window closes on its own. If AURA can't start, the window stays and shows why. Quit AURA in Settings stops it.

## 0.7.2 Alpha — 2026-11-24

- **A shortcut to open AURA.** Settings → Startup & updates now offers **Show AURA in the Start menu** (Windows), **Add AURA to Applications** (Mac) or **Add AURA to the app menu** (Linux), beside "Start AURA when I sign in" and saved with it, so AURA opens without finding its folder. It keeps working after AURA updates itself, follows AURA to a new folder, and **Remove from this computer** removes it.
- **Setting up through an agent gets the download for your computer.** `SETUP-WITH-AI.md` says to use the bundled Python when the folder has one, so no system Python is needed.
- **Opening AURA from inside the download says what to do.** On Windows, double-clicking **Open AURA** inside the ZIP without extracting it failed with a technical message. It now says to unzip the download first (right-click, Extract All) and open **Open AURA** in that folder.

## 0.7.1 Alpha — 2026-11-24

- **Corrections save on upgraded workspaces.** A business saved by an older AURA could hold records that today's checks reject (Harbor Home had seven sources dated "2026-10-23" with no time). Every save checked the whole business and refused on any problem, so nothing could be saved or corrected, the owner's corrections included, and the error named unrelated files. Now a change is refused only for problems it adds; older ones are reported and shown once on Home as "N saved records need fixing", which settles itself once they are fixed. A plain date is accepted where a date and time is asked for, since it is an honest answer when only the day is known, and AURA's date labels show it as that day rather than the day before. Correcting a record whose link pointed at something deleted works: the change note's copy of the old value no longer counts as a live link.
- **Chats start one step sooner.** AURA's guidance now comes with a chat's first message instead of the AI reading the file first. In a trial at the model floor, Claude Code on Haiku took one turn fewer per chat (17–32% fewer tokens on short chats) and Codex on GPT-5.6 Luna used 19% fewer tokens, with the same answers.
- **Saving research and deliverables works the first time.** The guidance names the helper that saves new sources with how each was obtained, and the fields a saved deliverable needs; refusals say how to fix them in one step. `--input -` with nothing on stdin says so.
- **Run receipts are retired from the AI's guidance.** Nothing read them back, and a closed receipt read like proof the work was done. Existing receipts are kept and still validated; closing one now says plainly it did not look at the work.
- **Generated knowledge pages are made only on request.** They were never kept up to date, and an old page still showing a corrected price misled an AI. When AURA opens a workspace, out-of-date pages left by an earlier version move to `_old-snapshot-<date>-not-current` with a note, once; pages you make yourself and your own notes stay put. Saves and lookups no longer report on the pages.
- **Smaller fixes.** Codex's workspace Skill points straight to the guidance; the collections example includes the required business ID; lookups no longer repeat a title as its purpose.

## 0.7.0 Alpha — 2026-11-24

- **Steadier and safer.** One AURA runs at a time, so two copies no longer overwrite each other's settings. Stop can't freeze AURA. Backups take seconds and no longer block the rest of AURA. Unreadable settings are kept instead of overwritten. A gap that let a hidden second command through AURA's helper pre-approval is closed.
- **Scheduled tasks for every app.** Claude Code, Codex, OMP and Pi tasks run on the computer's own scheduler, checked for real on Windows and on Linux with systemd timers, and **Remove from this computer** takes them away in one step.
- **Teaching AURA works the first time.** Correcting a fact you told AURA updates it in one step. "Needs you" items say what would settle them, with **Work on this with my AI** and **Done**.
- **Usable by everyone.** Readable contrast in every style, accent and mode; touch targets of at least 44px; visible keyboard focus; motion that stops with reduced motion.

- **Remove AURA from this computer, in one step.** There is no installer, so deleting the AURA folder is the uninstall; its tasks on the computer's scheduler, starting at sign-in and the wake-up stayed behind. Settings → Startup & updates → **Removing AURA** now takes them away after one confirmation, says what it removed, and offers Quit AURA. Your workspace, and tasks your AI apps keep in their own schedulers, stay. On Windows, an empty AURA folder in Task Scheduler was read as "couldn't read the scheduler", so `remove-all` failed right after removing the last task, and clearing a wake-up that was already gone reported a failure ("The system wake-up could not be scheduled").
- **A shorter first run.** "A quick look around" and "You're ready" are now one closing screen: the welcome, then **Help me get started** or **Look around myself**, with the five places below for reading later.
- **Numbers in their units.** A collection can say what its fields are in (`"units":{"price":"USD","rating":"out of 5"}`), so results show "$7.50" and "4.5 out of 5" rather than 7.5, in the result panel, the list and the map. Nothing is guessed from field names; the example bakery uses it.
- **Typing straight after Alt+N** goes into the new chat; the first characters used to be lost while it opened.
- **"Needs you" items you can act on.** Opening one showed its saved record as stored (a dedupe key, "customer_response", timestamps to the microsecond, a file path) and offered no way to deal with it. It now says what happened and what would settle it, with **Work on this with my AI**, which fills the message box in plain words with the item attached and asks the AI to mark it settled once it really is (it checks with you first; CONTEXT.md now names the helper that does it), and **Done**, which clears it from Home and can be undone (and waits while a backup or move is running); the saved record stays one click away. A result in a collection lists its details as labelled rows rather than raw data, and says "No source" plainly.
- **Correcting a fact you told AURA works the first time.** A fact you stated is saved with your message as its source. Correcting it later was refused (the new words weren't in the old message), so an AI tried three times and then deleted the fact and saved two new ones, which needed your approval; with only a new statement, the old quote was kept beside the new wording. A correction now takes your new message as the fact's source.
- **Touch, keyboard and motion, as the Musts ask.** On a touch screen every control is at least 44px (most were 31 to 40). In the Modern style, text fields showed no keyboard focus at all; they now do, and every style keeps its own look. "Correct saved memory" starts in its text box. Reduced motion also stops the sidebar's turning arrows and a smooth scroll. On a phone, a message at the bottom of the screen used half the width and wrapped a word per line.
- **Goals that read the right way round.** A ranking goal said "4 · target 3 place or lower"; it now says "4th · target 3rd or better", and other lower-is-better goals say "or less".
- **Library suggestions for every focus you chose.** "Suggested for" showed every Playbook in each related area of work, Playbooks first, then took five: a bakery focused on local customers and grants saw two competitor and three SEO Playbooks (site migration among them) and nothing for grants, and the specific methods each focus area names never showed. Each chosen focus area now takes its turn, and what it names comes first, as the Playbook that starts there when one does.
- **Readable in every style.** A scripted check of every style, accent and mode at the largest text size, at phone and desktop width, found five things below WCAG AA: the "Skip to content" link in every dark style, the key hints beside New chat and Search in nearly every style, the message-box placeholder in the two console styles' light mode, and the change badges and credit line on result maps in dark mode. All now meet it.
- **Smaller fixes.** Opening a page while AURA is still loading no longer shows "AURA couldn't complete this action". Activity names a reply by its chat's name rather than "Your chat". A phone notice whose send ran out of time is tried once more, then left (it may already have arrived; retrying every few minutes for hours could repeat it many times), so at worst it comes twice. Preparing, copying in, reading or saving a sharing package shows what it is doing beside the button pressed, with "x of y files". "Continue in another app" with no other app connected offers **Open AI connections**. Ten functions nothing called are gone.
- **One AURA at a time.** Two AURA copies open together (an old folder started at sign-in beside a new version, say) each kept their own copy of the same settings and overwrote each other's changes, so a new chat could vanish from the list, and both sent phone notices and pulled scheduled tasks to themselves. Now opening AURA from another folder asks the open one to close first, as Quit does; if it's busy, it stays open and says so on its page. An earlier version's folder opened while AURA is open doesn't start beside it. "Start AURA when I sign in" and the wake-up that continues chats after a plan limit follow AURA to a new folder, as scheduled tasks already did, so the old folder no longer starts at the next sign-in.
- **Backups that don't freeze AURA, and much faster ones.** Opening Back up or restore with a few thousand files in a linked research folder took about a minute, and the backup about two, because each linked file was checked against every other one; with 6,000 files that is now 0.3 seconds and 5 seconds. A backup, restore, move to a new folder or sharing package also no longer holds up the rest of AURA: pages keep updating and other chats keep going, its progress shows file by file with Stop, and changes wait until it ends. A stopped or failed restore or move removes its unfinished copy. Already-compressed files are stored without compressing them again.
- **Stop can't freeze AURA.** Stop first asks the app to stop by writing to it, and did so while holding the lock every page waits on; an app that had hung and stopped reading could freeze all of AURA until it was restarted. The request now goes out on its own, with the 5-second force-close already set.
- **Linux tasks on systemd timers.** Tasks on the computer's own scheduler use systemd user timers, the native scheduler on most Linux desktops, which catch up a run missed while the computer was off; cron remains where systemd isn't running, and tasks set up on cron move over by themselves. Checked for real on Ubuntu 24.04 (WSL): a timer and a cron line each ran a task through the search path it kept. A folder name with `%` broke cron lines; it no longer does.
- **Scheduled tasks on the computer's own scheduler, checked for real.** A task set up on Windows ran end to end through Task Scheduler with Claude Code. On macOS and Linux, tasks now keep the search path their AI app was found on (those schedulers start programs with only the system folders, so runs would have said the app wasn't installed); "Start AURA when I sign in" and "continue even when closed" keep it too. On laptops, Windows no longer skips runs on battery, and a run missed while the computer slept happens once when it is back, as on macOS. A paused macOS task stays paused after the next sign-in. When AURA runs from a new folder (an upgrade), its tasks follow it rather than quietly stopping once the old folder is deleted. On Linux a run waits out the previous one, and a folder name with an apostrophe works. A run for a business that has moved says so instead of working on the wrong folder. The task's panel shows its last runs with each reply, the goal and results destination change the task's own instructions directly (before, saving a destination said "Changes saved." and changed nothing), and "What would you like to change?" opens a chat that edits the task instead of failing. `remove-all` also clears tasks whose saved details are gone.
- **AURA's helpers are pre-approved only for what they are.** A `#` inside a word could hide a second command from the check ("x#; rm …" was approved as one helper); a helper option that writes or reads somewhere else (`--output` outside the workspace, `--workspace` naming another one) now asks; and a program merely named `python` in some folder is no longer trusted as Python.
- **Helpers that change things through the open AURA window find it.** Archive, chat organization, goals, permissions, recovery, agents and context settings assumed a fixed address AURA never uses; they now read where AURA is running.
- **Fixes.** Stop no longer closes a kept-open app 5 seconds later, which could end the next request. A chat whose saved Claude account was removed says so without being left "working". Unreadable settings are kept as a copy and AURA says it started fresh, instead of overwriting them; settings are written so a crash can't leave half a file. A Codex account switch keeps its sign-in file private to you. AURA's background checks keep going after an unexpected error, and an automatic update waits for open built-in terminals. Phone notices wait a few minutes after a failed send instead of retrying every 15 seconds. "Start AURA when I sign in" can be turned off even when AURA's record of it is gone. A reply an app cut off at its length limit says so. The local server refuses a request line that names a full address.
- **Smaller fixes.** Alt+N opens a new chat on a Mac too, and shortcut hints show ⌘ and ⌥ there. A browser's harmless layout message no longer shows as a red error. Account links and sharing packages say when they couldn't be read, with a way to try again, and update buttons work again after a failed check. A goal the whole business shares is a "business goal" everywhere, and search lists saved records under Knowledge. The ViralTrac summary leaves out "unknown" coverage and connection IDs. CONTEXT.md says a stated fact's `statement` is copied from the person's message, gives `made_at` a format, and no longer offers `--search` on projects.

- **Every app can run scheduled tasks AURA can manage.** Claude Code, Codex, OMP and Pi have no scheduler AURA can reach from their command line, so their tasks go on the computer's own scheduler (Task Scheduler in an AURA folder, a launch agent on macOS, the person's crontab on Linux). The chat that sets one up turns the timing into a simple form; after that, pause, resume, delete and changes to timing or instructions happen in Schedules directly, with no AI. Each run is one unattended request in the business's workspace, told to check what is already done first. Hermes tasks can now be deleted directly too. Codex desktop tasks still change only in Codex; AURA says so and offers **Ask my AI to do it on screen**. START-HERE.md explains removing AURA, including `workspace_os_schedules.py remove-all`.
- **Shorter opening instructions.** What AURA puts in front of a chat's first message is less than half as long: only what AURA alone can say about this chat. A copied request now carries the short business summary, so an AI that cannot read this computer still has the essentials.
- **Smaller fixes.** The line under a reply shows that request's cost when the app reports one. "Remembered for next time" says "Updated business details" rather than the business's own name. A chat keeps its model's friendly name. An app's status lines show only while it works. An Antigravity chat continued after AURA restarts keeps the model it was using, and AURA answers Antigravity's approval asks for reading its own guidance and running its helpers, as it does for Claude Code and Codex.
- **Schedules your AI app sets up itself.** Adding a task, or asking for a change, opens an ordinary chat with that app: AURA prepares a plain request, the app uses its own scheduling and asks what it needs right there, and the list shows the result. Hermes keeps its direct edit, pause, resume and exact-time creation. A task's links (the goal it serves, where its results go, the agent that runs it) are read from the task's own instructions, so tasks set up directly in an app link the same way. The hidden background setup, its fixed reply format and its question form are gone. Codex tasks change only in the Codex app, so AURA lists them and says so instead of opening a chat that cannot reach its scheduler. **Add context** and **Personalize AURA** reuse a chat only while it is unused; after that each opens a new dated chat, so no single thread grows without end, and saved memory carries what matters.
- **Saving what the person said is one step.** Give remember.py their message as `said` and write the fact in their words; AURA keeps the message as the source and checks the wording. A failed check says how to fix it, and the guidance is shorter.
- **Real apps, checked when you choose.** `python tests/real_apps_check.py` runs connect, save in one app and find in another, stop and continue with the AI apps on this computer, on their own models or named ones, in a throwaway workspace. Before a release it runs at AURA's model floor (Haiku / GPT-5.6-Luna class, High effort).
- **Smaller fixes.** One message when a connection drops, with Reconnect. A paste too long for one message says so. A new-chat link opens a new chat. AI connections is labelled as such when opened from Settings. The token count under a reply shows how much was re-read.
- **AURA's own helpers no longer ask for approval.** When Claude Code or Codex asks before running a command, AURA answers for its own helpers, run from this AURA and workspace. Helpers that remove records, set up or move a workspace, share outside it or build AURA itself still ask, as do other programs and anything mixed in, piped or redirected. Full access is unchanged.
- **Phone notices: only what happens after you leave, after a wait you choose.** Texts start once you've been away from AURA for 10 minutes, or 5, 30 or 60 if you prefer. Scrolling and moving the pointer count as being here, a fresh start counts as here, and work that finished while you were at the computer stays there. Plan limits now reach your phone too. When many are due at once, a few arrive and the rest as one line; a send that fails is tried again rather than lost.
- **What you tell AURA, every AI app knows.** Facts saved in one app come back in another: the summary every app reads now starts with what is established about the business (facts and rules it stated, what it offers, current decisions), AURA's look-up returns the newest few alongside whatever matches, and look-ups match simple word forms ("closing" finds "close", "Sunday" finds "Sundays"). The guidance names where common things go, so a small model saves a stated fact in one step instead of reading schemas. Saying a fact again is harmless, a closing full stop no longer fails it, and what was saved is listed after the chat by what it says.
- **Connect your AI: Continue works.** It uses the app's own recommended model; before, it failed for every app and the reason was hidden at the bottom of the dialog. Errors in long dialogs now scroll into view.
- **Any business name works.** Accents become plain letters (Café → cafe), names in other alphabets get a short ID instead of a command-line error, and a similar name gets its own business.
- **Your settings stay yours.** An AI app looking up past chats in another workspace no longer changes which workspace AURA opens next, and the test suite keeps its own settings folder.
- **Smaller fixes.** The new-chat picker and Continue in another app name the other AI apps on this computer, with a link to connect one. Schedules use the model you already set for an app (not the first, often costliest, in its list), say when an app keeps its schedules to itself, and a change to an existing task can use the task's own model. A message too large to send says so instead of "AURA is not responding". A window left on another workspace's business opens this workspace normally. Continue in another app shows only beside a chat. Hermes schedules and one-off runs on its current endpoint (listed as custom) now name the real provider, as chats do, so a local model that needs its key is reached.
- **Fixes.** Chats in Claude Code, Pi, OMP, Hermes and Antigravity no longer stay at "Starting your AI" (a regression since 0.6.0), and a failure while reading an app's events now ends the request with its error instead of waiting. A goal continuing on its own no longer crashes when its retry is checked. Custom dates, This month and This year follow your own calendar. Estimates at API prices charge cached input at its cached price and recognize dated model names. "By model" and chat headers use model names; a stopped request says so instead of an empty reply; Continue in another app steps aside in Your aura; reply shortcuts ignore "don't switch to…". Opening localhost takes you to AURA's address.

- **Use ViralTrac from AURA or your AI app.** Business-scoped pairing keeps credentials in the computer's protected store. Start from either product's existing connection settings. Read a dated marketing summary with source readiness, save useful evidence, and refresh the same reporting period in place with a before/after comparison. The same operations are available through the CLI; existing AI tools remain available.

- **Keeping up with your AI apps.** AURA never updates an app itself; each updates the way it always has, and you can still hold off. AURA reads each connected app's version (no AI request) and, after an app updates, checks that it can still list its models, reach the app and read its scheduled tasks, saying in one line if not. It notes what is new from what the app reports ("New in Codex 0.164.0: 2 commands (/review, /plan)"). Where the app can say an update is available (OMP, Hermes), the bell says so once; Settings → AI app versions shows each app's version with an Update button that runs the app's own update in the built-in terminal.
- **Models an app no longer offers.** A chat, agent or default that names a retired model is said once, with where to choose another.
- **An app that is gone is named plainly** ("Codex isn't installed on this computer anymore. Reinstall it, or continue this chat in another app."), before you write rather than after you send.
- **Hermes from your phone, in AURA.** Settings → Phone messages shows Hermes's own messaging gateway (Telegram, Discord, WhatsApp and the rest it connects) with Set up, Start and Stop, which run Hermes's own commands in the built-in terminal. Turn on "Show my phone chats" and pick a business: your new conversations with Hermes appear there marked with where they came from, the bell rings once, and an open one updates within seconds. Chats from anyone else stay in Add existing, named by sender. Continue in Hermes, or move the chat to another app as usual. While Hermes is answering a phone message, AURA waits for it rather than sending over it. AURA only reads Hermes's records on this computer; no AI request.
- **Notices on your phone.** An opt-in sends finished work, work waiting for you, and problems to your own chat through Hermes's `hermes send`, only while you're away from AURA, once each. Hermes keeps the bot and its sign-in; AURA holds no token.
- **The latest reply's shortcuts.** A site the reply mentions opens in your browser (Open preview for one running on this computer). When a reply suggests continuing in another AI app you have, a Continue in button opens that move; Back to the original and catch up was already there. Each request now mentions which other AI apps are on the computer, as information.
- **"Using your screen."** When an app starts controlling the screen, mouse or keyboard, AURA says so once, so you don't type over it.
- **Where your apps keep their conversations.** Accounts & backups lists each app's folder: AURA's backup keeps the business and saved work, and these hold the apps' full conversations.

## 0.6.0 Alpha — 2026-11-18

- **Your aura, rebuilt around what your work produced.** Connections, Time and AI effort each take the whole picture while your world keeps turning small in the corner. One period choice (quick picks or your own dates) applies to all of them, each compared fairly with the period before. Click anything for its own card; each view opens with a few plain takeaways.
- **One visual language.** Colour is the area everywhere, one line style shows what flowed (a pulse while work runs), and the world grows, blends and stays readable from a handful of records to tens of thousands.
- **Where work came from.** "Made in" names the AI app and conversation behind saved work, including work done directly in Claude Code, Codex, Pi, OMP, Hermes or Antigravity, and the connected services it relied on, with a warning when one of those services is turned off or removed.
- **AI use you can act on.** AI effort shows what spending produced, each app's plan limits and each task's share of them, and, if you turn it on, estimated cost at API prices for apps that report only tokens.
- **Smoother work across apps.** Continue any chat in its own app's screen from the built-in terminal; the bell tells you when work was saved outside AURA's chat.

- **Plan use in AI effort.** Each app's current plan limits show as they last reported them ("Codex weekly limit 62% used · resets Friday"), and "Plan use" sizes the chart by how much of each limit the work used. Each request's share is measured from the plan level just before it and the last level it reported, which the apps already send; where that isn't clean (an older level, or two requests at once) the share is split by tokens and marked ≈. A nearly used-up plan gets a takeaway.
- **Cost says whose number it is.** A cost the app estimated itself shows with ≈. Settings has an opt-in, off by default, to estimate cost at API prices where an app reports only tokens: AURA downloads OpenRouter's public price list (nothing about you is sent) on the Library's Refresh and at most weekly, keeps only price changes with their dates, estimates each request at its day's price, and leaves unknown models as tokens. Estimates show as "≈ $X at API prices", apart from reported cost.

- The browser's Back also steps back between views (Time back to Connections), as it does through selections. On a phone the view gets the screen: the small world and the area chips step aside and row names take a third of the width. Time works out a period's changes once per repaint.

- **One period for every view.** Connections, Time and AI effort share a choice in the top bar: since your last visit, this month, the last 3 months (the default), this year, all time, or custom dates. Connections' lines count the period's saved work or AI use, Time shows the period's changes and timeline, and AI effort the period's use. Each period is compared with the period of the same length just before it, so a few days are never set against a whole month. Saved links now record when they were saved, and `/api/effort` returns AI use for any period.
- **The side panel works like the prototype's in every view.** Clicking anything shows its own card (what it is, its facts and actions), with the view's part under it: its connections, its changes in the period, or its AI use. With nothing selected, each view opens with a few plain takeaways worked out from the records ("Most saved work in the last 3 months went into Wholesale prospects"), each opening what it is about.
- **Connections has room to breathe.** One slim toolbar (what the lines show, as chips, and zoom with a Fit button), a one-line lede, and the full explanation behind "How to read this". The diagram fits the screen when it opens and as it grows, until you zoom yourself. Saved work is named by kind where it adds up ("8 findings, 3 results changed, 1 output").
- **Search reaches every view.** In Connections matches stay bright and the rest steps back; Time keeps the rows and marks that match; AI effort keeps the conversations that match.
- Open chat sits bottom right in every view.

- **One visual language for the aura.** Colour means the area in every view, and one line is drawn everywhere: a fine bright core in a soft glow, coloured from where it starts to the area it reaches, with end dots; a pulse travels along it while work runs; a dashed hairline means linked with nothing along it yet. It replaces five different line styles. The tour now teaches these rules.
- **Connections, Time and AI effort take the stage**, as the prototype's views did, with the world turning small in the corner and lighting what the view points at; the panel beside holds context and details and can be resized from its edge. "Give it the whole screen" is no longer needed.
- **Connections** boxes carry their area's colour and how much went through them, and the diagram's lines take their areas' colours.
- **Time** is a real timeline: rows for goals, decisions, work, scheduled tasks and places in their colours, a date axis, a bright line for today, what is coming to its right, and dragging sideways. When nothing is new since your last visit, it shows the last two weeks instead of an empty page.
- **AI effort** is a large readable chart with grouping and measure as chips, this month against last month, ranked bars beside it, and wires on the globe only for the app or agent you point at or select.
- Goal ring names sit in small pills so they read over bright land.

- **Getting around the world is simpler.** Find stays; the "Show what belongs to" list is gone, because selecting anything already lights what belongs to it. Area chips show the busiest few and fold the rest into "+N more". Back, Show everything and the whole-screen switch sit in one row, and the browser's own Back steps back through what you selected.
- **More on the world.** A selected project outlines each area it spans and names itself. Three or more scheduled tasks on one area gather into one clock with their count. In the middle distance, faint roads join named places that a saved finding ties together. More than a dozen apps and agents fold into one "+N" mark that opens them in Connections.
- **The full-screen Connections diagram zooms and pans** (buttons, Ctrl+scroll, drag the background). The older styles draw it their own way: square boxes and right-angled connectors in the 90s, console and mono styles.
- **What the spending produced.** AI effort counts the records each app's, area's or model's conversations saved, can be sized by saved work, and shows cost per saved record where cost was reported.
- **A warning when work depends on a broken connection.** When a connected service this business's work relied on is turned off in its app's settings, or was connected there and is gone, its area says so (with any scheduled task there that runs in that app) and the bell rings once.
- **Work saved outside AURA's chat rings the bell.** Findings, decisions and outputs saved directly in an AI app or by a scheduled task are announced once, grouped by where they were made ("Claude Code saved 2 findings"), and open from the bell. Desktop alerts now say what happened instead of "Your reply is ready".
- **Connected services everywhere.** Pi, OMP and Hermes conversations count too; Claude Code connections added the default way (kept per folder) and Hermes's own list are recognised; a service removed later still counts for the work that used it; and the Library says what the conversations that used a service saved. "Made in" now also recognises work done directly in Pi, OMP, Hermes and Google Antigravity from the session each names for its commands.
- **One switch for reading the apps' records.** Settings ends with a checkbox: turned off, AURA does not read the AI apps' records for "Where was this made?" or services used.
- Large answers from AURA's local server are compressed: the very large world arrives as about 200 KB instead of 3 MB. Building it takes about half as long.
- Fixed: Continue in terminal and Codex sign-in started Codex in its noninteractive mode; OMP's direct work was not recognised because its session file starts with a title line; the Send button now shows when a chat is open in the terminal.

- **Continue in terminal.** A chat's plus menu, its details and Ctrl+K open the same conversation in its own app's full screen (Claude Code, Codex, Pi, OMP or Hermes) in the built-in terminal: the app's resume command for that exact session, in the chat's folder, run as AURA runs that app. Every command, dialog and plugin the app has works there. While it is open AURA does not send to that chat, so two never write to one session; when it closes, AURA reads what happened there.
- **The services your work relies on.** AURA counts the connected services (Gmail, Stripe, Google Calendar…) each conversation called, from the Claude Code and Codex logs those apps already keep, including delegated agents. Only services you connected count (in an app's settings, as a claude.ai connector or through a plugin); the apps' built-in tools do not. A service connected in several apps is one service. "Made in" says what a piece of work used, each place on the world says what it relies on, the Connections view shows services as inputs feeding the conversations that called them, and a service's Library details say how often this business's conversations called it. Logs are read once and then only what was added; nothing is asked of the AI.
- Connected services read the same everywhere: names like `openaiDeveloperDocs` show as "OpenAI Developer Docs".

- **Satellites around the world.** AI apps (a satellite with its initials) and agents (a small robot) ride a ring just outside the world's edge, at the angle where their work lies, so they turn with the world without covering it; zoomed in, they ride the edge of the view. They keep clear of the goal headline and the corner map, spread so none touch, and dim when their places are round the back.
- **A gentle turn.** Left alone, the world turns slowly (about four minutes a revolution). It stops while you move the pointer over it, select anything or zoom in, never runs for reduced motion, and draws only as often as such a slow turn needs.
- **Goal rings start from the same point**, so how close each goal is to done compares at a glance. A working one sends a current down to its places; in the effort lens each sends wires to where its AI use went, as thick as the use.
- **Every lens shows on the world.** In Time, each place says how many of its things changed in the period, and the list beside the world is grouped by place (goals first), not one long stream. In AI effort, the wires and each satellite's share are on the world.
- **Goal rings take the colour of the place that feeds them**; a goal nothing feeds yet is neutral. Uncharted areas move to open water instead of overlapping charted land.

- **Readable at any size.** From orbit the world names only places (and what needs you); in the middle distance it names a few "cities", the busiest tracked things with how much is recorded about each; up close it names things, still within a budget. Small lights can only be pointed at once you are close enough to see them, so a crowded world never fights for the pointer. Light is shared out across what is visible, so a large world is lively rather than blown out.
- **Colours that mean something.** Places in the same operating area share a colour family in their own shades, so competitors read as competitors; a big world has a handful of colours, not dozens. A collection with no findings yet keeps a quieter colour until it earns a family.
- **Land grows with knowledge.** How much of the world is land follows how much is known, from a few islands to one landmass with soft regions. Bridges now mark only unusually strong links between places that do not already touch, so they stay meaningful as everything connects.
- **The sky is readable.** AI apps carry their own colour and initials and agents a person mark, on an arc above the world (a column when you are zoomed in). They are visible at rest, light up while working, and in the effort lens show their share of AI use. An app that is working appears even before it has any recorded use.
- **Every lens works with the world.** Pointing at a row, a timeline mark or an effort block shows where it is on the world and which AI apps were involved. An open effort block narrows the world to its places and can be followed into Connections with the same measure.
- **"Made in" on AURA's own screens.** Findings, decisions, lessons, sources, records and files say where they were made (the app and conversation, a scheduled task, or an AI app session), or offer "Where was this made?".

- **Connections reads like a map again.** Columns hold groups (AI apps, each Library type with how many more are in the Library, files, agents, conversations, scheduled tasks, areas, findings, outputs, goals), each thing has its own small mark, and pointing at anything traces its whole chain. Lines say what they carry: saved work by default, or requests, tokens or cost. A thicker line carried more; a dashed one is a recorded link with nothing along it yet.
- **Work you can see happening.** AI apps and agents sit in the sky beside the world. One that is working lights up, says what it is on, and sends a current to the areas its conversation reaches; the same chain moves in the diagram. What it saves is picked up within seconds and rings briefly where it lands. A scheduled task's clock shows when it has just run.
- **One continuous world.** Area borders blend instead of meeting in hard lines, areas that share recorded work are pulled a little closer and joined by land bridges, and a finding kept in two areas sits on the border between them. Busy, recently changed places glow like cities; crowded worlds show fewer names.
- **Made in an AI app, not only in AURA.** Work saved directly in Claude Code notes its session. For anything else, "Where was this made?" reads the AI apps' own session records on this computer for an exact match: the record's id in the save that created it, or the app's own write of a file. More than one match, or none, gives no answer rather than a guess. Found answers are kept and drawn as links.
- **Find anything.** The world's search also finds conversations, files, agents and Library items, and opens their chains.
- **Saved outputs are named as outputs**, not as evidence.

- **See what each piece of work produced.** When the AI saves a finding, decision, lesson or result through AURA during a chat AURA started, AURA notes that chat on it. The AI is asked for nothing extra, and work done elsewhere honestly shows as "not recorded". When a chat finishes while your aura is open, one line says what it saved and changed, with a way to see it.
- **Connections follows the whole chain.** Select anything to see everything recorded as flowing into it and everything it led to, in the panel and as a full-screen diagram. With nothing selected, the diagram shows how your work flows: what your AI used, the conversations, what they saved and the goals they serve. Each link says what it records, and a collection's contents are counted rather than drawn as hundreds of lines.
- **One place for what changed.** Time opens on what changed since your last visit, lit on the world, with a way to fly through it; the timeline is beside it. Home says it once.
- **AI effort is one chart.** Group it by AI app, by what the work was for, or by model; areas keep their world colours, and a block opens the conversations behind it and what they saved. A selection counts only the conversations in its chain.
- **The year poster is part of Share**, previewed exactly as it downloads.
- **A calmer, lighter world.** An area's glow follows what changed there recently, not how much it holds. A still world is no longer redrawn, an unchanged world is not sent again, and the very large sample loads about 40% less data.
- **Fixes.** The full-screen Connections diagram no longer disappears beside a long list, and following a link to a conversation or file keeps the camera where it was.

## 0.5.0 Alpha — 2026-11-17

- **Your aura is a place to explore and work.** A dedicated section draws the organization's saved collections, findings, changes and measured goals as an interactive world. Explore, move through time, open the underlying saved work beside it, and prepare an image to download or share. The world reflects saved records; it does not invent business progress.
- **Home and Knowledge lead with useful work.** Home brings attention, running work, recent results and goals together. Knowledge organizes saved information by area. An example business lets new users explore before connecting an AI.
- **Clearer Library, Files and projects.** Browse guidance by topic, keep skills and tool inventories available deliberately, use favorites and recent items, and resize navigation and reading panels. File views and project filters make larger workspaces easier to browse.
- **Broader creative expertise.** Animation, audio and music, 3D production, creative localization, accurate references, continuity and finishing guidance extend the reusable content knowledge without tying it to one model or tool.


- **Checked with every connected AI app.** Short real chats through Claude Code, Codex, Hermes, Google Antigravity and OMP, a real handoff between apps, and real scheduled tasks in Hermes. Fixes from that:
  - Every "continue elsewhere" control opens the one Continue in another app dialog, which carries the latest exchanges (not just the last reply), and the continued chat keeps the original chat's name.
  - Choosing a model for a newly connected app shows its models; a provider seen for the first time starts selected.
  - Hermes tasks with a named provider no longer report that their model settings could not be confirmed (AURA now reads Hermes's `provider` field).
  - A chat is never named after AURA's own request framing; it uses your first message.
  - A failed reply is shown once, in the conversation, not again in a banner. The activity log reads "Connected to your AI".
  - A task's panel opens with how it is doing, and a finished message about a deleted task clears itself.
- **Every settings page and dialog checked** in all six styles, light and dark, at desktop and phone. Version history names files by what they are (the collection or measure), the "not checked yet" mark is visible in every style, Usage and spend names apps properly, and long notes wrap.

- **A calmer, clearer AURA.** Text is a size larger and easier to read, sections sit on the page instead of in boxes inside boxes, and each screen leads with what matters most. The design guide (`docs/design.md`) is now guidance for people and AI agents: the six jobs people use AURA for, three levels of importance, a two-level limit on detail and a character sheet for each style.
- **The business leads the sidebar.** Its aura and name sit at the top, with one plain status line: what needs you, what is working, what is new, or "Up to date". It opens Activity in place of the bell. **New chat** is a clear button, then Home, **Knowledge**, **Files**, Library and **Schedules** (the new names for Business & memory, Files & media and Scheduled tasks). Chats are one list: pinned, each project, then recent.
- **Home in order of importance.** The business on top, then Needs you, Running now, Pick up where you left off, This week, Goals beside Collections, and What we know with its areas as chips. Collections say when they were last checked in plain words.
- **The message box has one clear action.** The AI app and model share one chip with the chat's permissions next to Send; until an AI is connected Send reads Connect AI. "Using <business>" shows what a chat draws on, and an open chat has **Continue in another app** in its header.
- **Library starts with what fits.** "Suggested for <business>" lists the methods your focus areas point to; topics are chips and type is one choice.
- **A simpler aura.** It is the business's face: colours from its focus areas, and movement only while your AI is working. Brightness and the broken ring are gone; what needs attention is said in words on Home and in the status line.
- **Collections show what is in them.** On Home and in Files, a collection shows a small dot map of its places (yours highlighted) or its first results, drawn from the saved results.
- **Files grouped by project** when every project is showing, and scheduled tasks say how they are doing: Running fine, Needs attention, Paused or Waiting for first run.
- **Every style checked.** All 46 style, accent and mode combinations meet WCAG AA contrast, including status text on its tint; nothing overflows or scrolls sideways at phone or desktop widths or at the largest text size. Opening a page or panel puts focus on its title.
- **Usage and spend beside your profile.** A small gauge next to your profile opens Usage & spend from any page, in place of the link in the corner of the chat.
- **Plain words.** Measurements show under their measure ("Map pack rank · 2 · Nov 9") instead of record IDs, and a broken scheduled task is one sentence with **Set it up again**.
- **Every style, every component.** Buttons, fields, cards, dialogs, headings and the selected sidebar item take each style's look from shared roles, so Classic mono, the 90s and 2000s styles look right on new screens too. Layouts adapt to the space they actually get, and the side panel slides over the page when both would not fit.
- `tools/ui-snapshots.mjs` captures the main screens in every style, light and dark, at phone, tablet and desktop widths.

- **Home shows your business at a glance.** AURA now opens on Home: the message box on top, and under it what changed, what needs you, what you know, your goals, what is kept current, your agents and recent results. Sections appear as real work fills them, every row opens the record behind it, and every number is a count of saved records. **New chat** stays a clear, focused chat. A new business sees first steps, including **Research my business**.
- **The aura.** A small mark beside the business name, drawn only from saved state: colour from your focus areas, brightness from how recently findings were reviewed, a broken ring when a finding is challenged, and movement only while a request is working. Select it to see the facts behind each part.
- **What we know, by area.** Home lists every area AURA has guidance for and lights the ones with saved findings. Choosing an area prepares a request; nothing runs until you send it.
- **An example business.** **See an example business** (Home, or Ctrl+K) opens a made-up bakery in its own workspace, filled in and labelled as an example everywhere, so you can look around or record a demo without showing real information. It is built through the same validated helpers as real work.
- **A business summary for any AI app.** `scripts/workspace_summary.py` prints one short, read-only picture of a business (JSON, or plain words with `--text`), and `GET /api/summary` returns it to custom views.
- **New recipes: showing and deciding.** Second opinions from several models, a morning brief, a page of claims and proof, a website check against memory, a portrait of the business, an imagined customer panel, and a what-if before a decision.
- Fixed: research saved for the Funding & Impact area was rejected as an unknown area.

- The Library lists items as soon as you select a type. Playbooks have their own tab, topics are optional filters, and Funding & Impact has its own topic. Grant Funding links directly to application writing as well as prospecting, preparation and award management. Files & media keeps its selected file type in sync with the results.
- Grant and RFP guidance now covers form-ready answers, consistent budgets and draft handoff. Funding guidance distinguishes family funding, angels, venture funds and lender requirements. Research reviews check for overlapping datasets, and supporter workflows deliver usable outreach materials.

- Catch-up advances after a successful receiving reply. It uses the last delivered exchange when available and identifies gaps in a shortened handoff. Terminal attachments capture the selected text or recent output when clicked. Terminal tabs reconnect after a dropped connection, and Linux and macOS shells acquire a controlling terminal.
- Deadline notices open the exact saved item and show its calendar date. Watch notices name a change, and checks can carry unread links into the next run. Explicit pipelines keep their board at any stage count, and scheduled work shows multi-week intervals.
- Business record reads reject redirected business roots and refresh cached text when a file is replaced with its original size and modification time.

- **A more polished, consistent interface.** One set of design tokens for text, colour, shape, depth and spacing. Personalization → Text size now scales the whole interface, and a new Compact density option fits more on screen. Dark mode is consistent: leftover colours from an older theme are gone, including a purple focus ring, and maps shade to match. Buttons, inputs, chips, empty states and focus rings now share one look, with gentle motion that respects reduced motion. See [Interface design](docs/design.md).
- **Saved items open beside your work.** Results, records, goals, tasks, files and library items open in a side panel next to the page or chat, with **Expand** for the whole work area. Archiving and board moves show **Undo** instead of sending you to Archived & deleted.
- **Find and do things faster.** Ctrl+K searches and also runs actions ("Add goal", "Add scheduled task", any setting). Settings is one page (Ctrl+,) grouped into General, AI & accounts, Workspace and Help, with search. The bell opens **Activity**: work running now, then notifications.
- **Clearer places and words.** Agents moved into the **Library** as a tab, **Share or import** moved to the workspace menu and Settings, and each place has one name everywhere. Empty places explain themselves and offer a first step your AI can take ("Suggest goals", "Suggest a scheduled task").
- **Results say where they came from.** Saved results show the same small marker everywhere: your correction, how many sources and when they were checked, or "No source". After a reply, results the AI saved or checked appear as cards in the chat that open the result.
- **A neutral Modern look.** Backgrounds, panels, borders and text are now true greys in light and dark mode (dark mode is a soft near-black), so the accent is the only colour and Forest, Ocean and Clay each look right. A new **Mono** accent makes the main buttons black in light mode and white in dark.
- **Styles with their own accents.** Personalization → Style offers Modern plus five looks from computing history: **Classic mono**, **90s desktop**, **90s console**, **2000s desktop** and **2000s console**. Each changes type, shape, edges, depth, scrollbars and colour, works in light and dark, and brings its own accents that set the colour and a signature detail of that era (for example 90s desktop's Teal colours the desktop behind the chat home; 90s console's Charcoal adds a dark case and a four-colour stripe). Choices preview as you pick them and only stick when saved. Everything stays where it is and works the same, and every combination meets WCAG AA contrast.
- **No more half-updated AURA.** If AURA's files change while it is open (a Git pull, a synced or copied folder), it now says **AURA was updated. Restart to finish.** with a Restart button, instead of rejecting new settings with confusing errors.
- **Usage shows which account.** The plan-limit popover now names the account its limits belong to (its saved name and shortened email), with **Switch** when another saved Codex or Claude account could take over. Other apps show their own sign-in when they report it.
- **Watches keep knowledge current instead of piling it up.** Any repeated check (research, competitors, prices, grants, local search, opportunities) now folds what it finds into the organization's findings: new evidence supports, challenges, extends or replaces what is already known, and a finding is added only when it is genuinely new. A collection's page shows **What we know** (each finding with its status: Supported, Unverified, Challenged, Needs review or Replaced), what keeps it current, and when its findings were last reviewed. Findings open in a readable panel with their evidence and quoted sources, the same everywhere in AURA. Each watch keeps its sources as links and key quotes, or also as full copies, and always keeps a copy of fragile sources. Upkeep (rechecking findings that are due, merging overlaps) happens inside the watch's own task, so there is nothing extra to schedule. The ten focus-area watch starters use the new method; the method itself is in `core/policies/keeping-knowledge-current.md`.
- **Continue a chat in another app.** A chat's details (⋯) and Ctrl+K offer **Continue in another app**. Where the receiving app can import the original (today OMP, from Codex or Claude Code), the full conversation moves: AURA runs that app's own importer in a built-in terminal, types the chat's exact ID, confirms the copy from the import record, closes the importer and links the new chat. Every other pair gets a handoff that carries where the work stands, the latest exchanges, the goal, project and folder, and asks the new chat to check the current state before acting. Both chats link to each other, the original says that messages there start a separate version, and the dialog says what carries over, what it costs and which permission setting the new chat uses. The plan-limit backup app uses the same richer handoff.
- **Catch up instead of copying again.** A chat that was continued elsewhere offers **Back to Codex, caught up** (or whichever app it came from), and the Continue dialog lists linked chats first: the existing chat receives what happened since, the latest exchanges and a check of the current state, and continues from there, so there is no third version. The plan-limit prompt offers the full conversation when the backup app can import the chat.
- **Open files stay current.** A file open in AURA reloads its preview when your AI or another app changes it, using a cheap size-and-time check; edits in progress are left alone. SVG images now preview (served sandboxed), and web pages open in your own browser from **Open in…**.
- **Sign in where the error is.** When a chat fails because its app needs a sign-in, **Sign in in terminal** runs that app's own sign-in (`claude auth login`, `codex login`, `omp login`, Pi's `/login`, `hermes setup`) right there.
- **A built-in terminal.** Ctrl+` (or Ctrl+K → Open terminal) opens a real terminal on this computer in a dock under the work area, with tabs, that stays while you move around AURA. It uses each system's own pseudo-terminal (Windows' built-in pseudo console; Python's standard support on macOS and Linux), so nothing is installed; the screen is xterm.js, bundled and loaded only when used. **Add to chat** captures the selected text or recent output for you to review and send. Accounts & backups can run `claude setup-token`, `omp login` and Pi's sign-in in it. Plain terminals get your normal environment, never AURA's saved keys. Drag its top edge to resize it; the height is remembered. All open terminals share one connection to AURA, so many tabs never slow the page. Terminals end when AURA stops. The window that opens AURA now shows a short header: version, workspace and address.
- **Faster with lots of records and big folders.** With 3,000 saved records, saving dropped from about 12 seconds to under 1, opening a file from about 7 seconds to 0.1, the memory page from 3.2 seconds to 0.1, and preparing your AI's context from 3.4 seconds to 0.2. Records are read once and shared, and folders are walked once without following links. A workspace with 70,000 files (including large linked folders) lists them in about 1 second instead of 42. Large text, CSV and log files now preview their first part read-only instead of showing nothing.
- **Fewer tokens per message.** The chat-list description request is sent in full on a chat's first message and every fifth after that; the others carry a short reminder. `CONTEXT.md` is shorter. `workspace_collections.py show` prints a compact view of a collection (`--full` for everything). The AI's message says the business is already selected, and `CONTEXT.md` names the preference, attention and platform-change helpers, so the AI skips steps it used to take. The interface's scripts and styles are revalidated instead of downloaded again, and helpers load the validation library only when they validate.
- **Only real changes ring the bell.** When a watch run finds material changes, the bell says so once ("3 changes in Grants") and the collection shows a dot until you open it; opening the notice goes straight to its changes. Routine checks stay quiet.
- **Reading across workspaces.** Settings → Reading across workspaces lets your other workspaces on this computer use what this one knows, such as research findings, when relevant. It is off by default and set per workspace; reading never copies or changes anything, and the AI says where context came from.
- Saved monitoring plans now link to the watch they belong to, and a watch lists the sources it remembers. `workspace_collections.py instructions` prints the run instructions for a collection, so a task your AI sets up in chat gets the same method as one made through the scheduled-task form.
- Fixed: opening a deadline or goal notification no longer also says "Open your AI app to review this request."
- Fixed: about 1 in 64 chats got an ID starting with "-", which command-line tools such as `workspace_goals.py link-chat --chat <id>` read as an option and rejected. New IDs never start with "-", and the tools accept existing ones.
- Quick setup asks less: after choosing an AI app, **Continue** uses its recommended model, and choosing a model is optional. Open pages refresh themselves when you come back to AURA after a while.

## v0.4.0 — 2026-11-09

- Boards work as pipelines: a `status` or `stage` field gives a board from the first result, and cards move between columns by drag-and-drop or **Move to…** (including a new stage), saved as your correction with the original kept. The bell reminds you once when a saved result's deadline is within 14 days, skipping seen or finished items. The grant workflows flag slow government registrations early, and donor stewardship includes gift receipts.
- New **Funding & Impact** area with four Playbooks: **Grant Funding** (case for support and grant-ready facts saved for reuse, grant prospecting and fit, applications that record each decision and funder feedback, award management and reporting), **Supporter Fundraising** (appeals, donor stewardship and retention, volunteer recruitment and retention), **Impact Measurement and Reporting**, and **Investor Fundraising**. Also **Client Proposal and RFP Response** (Marketing) and **Evidence Synthesis and Literature Review** (Industry Intelligence). The Grants, Nonprofit, Services & B2B, Startup and Research focus areas now point to them.
- **Focus and focus areas.** An organization's focus is its description plus focus areas it chooses (Local business, Multiple locations, E-commerce, Services & B2B, Nonprofit, Grants, Membership & community, Startup, Research, Creative & content), combined freely. Focus changes emphasis, never capability: chats get a short note once per chat, `enter.py` includes it, the home screen offers up to three quick starts (one-time or ongoing watches set up with the app's own scheduler), new goals offer suggestions, the library shows "For your focus", and collections open in a fitting view. Choose or change it in Business & memory, with suggestions from the description; your own or imported areas live in `knowledge/focus-areas/` and never get overwritten by updates. `scripts/workspace_focus.py` and `/api/focus` do the same outside the interface.
- Workspace goals can track a number with a target. The goal shows the latest value, a **Reached** badge when the target is met, and the bell says so once; completing it or setting a new target stays your choice.
- Saved results can be shown as a **Map**, **Chart** or **Board** (Show as, beside the result filter), offered only when the results suit them. The map uses Leaflet with OpenStreetMap imagery, keeps viewed areas so it still shows offline, numbers pins by `rank`, marks `yours: true`, and colours by any small-set field; addresses without coordinates are found through OpenStreetMap's lookup only after you agree, once each. Chart compares results by a number; Board groups them by a status-like field.
- Project pages start with **What's running**: a plain sentence per linked scheduled task (when, which app, where results go and how many wait for review, the goal it serves, and whether it is working), built from saved links rather than a model, with **Change in chat**. Workspace goals use the same sentences and show **Progress** from recorded measurements with their source and date.
- The map shows what changed (a ring on results new in the latest check, ▲/▼ for rank moves, faded pins for results no longer listed), colours or sizes pins by any number, hides groups from the legend, gives each place an **Open in Maps** link and its distance from your business, draws territories (`area` GeoJSON) and service areas (`radius_km`/`radius_miles`), and groups nearby pins once a map has 40 or more (Leaflet.markercluster). Charts show rank movement and, with **Over time**, each result's numbers across checks, from a short per-result trail that never creates a change to review. What's running lists tasks needing attention first.
- `scripts/workspace_views.py` (`rows`, `place`, `running`, `progress`) and matching API routes return the same data to the CLI and harnesses. Collection instructions and the local monitoring workflow ask producers to save places with address, coordinates and rank.
- Make the everyday save cheaper for any AI: workspace and per-request guidance point straight at `CONTEXT.md`, which now carries a one-line `remember.py` example; JSON helpers accept a file, `-` for stdin, or inline JSON and tolerate the UTF-8 BOM Windows PowerShell writes. `Business` gains an optional `description` that retrieval shows inline. A Codex "remember this" request fell from 9 tool calls and ~296K tokens to 4 and ~135K.
- `setup.py` accepts the `--allow-state-switch` flag its own workspace-switch message recommends.
- Setup asks what the business does (optional) and saves it as the business description; Business & memory can edit it later.
- Add any Agent Client Protocol agent from setup (**Add an ACP agent**: name plus launch command). It is saved on this computer outside the product folder, so upgrades keep it, and can be removed from the same place.
- When a native scheduled task stops at its app's plan limit (read from the app's own run records every 10 minutes), the bell says so once and offers to run its instructions now on another account, now in the backup app, or when the limit resets. The task itself stays in its app. Bell items for limits are labelled as such.
- Several accounts and backups (Settings → Accounts & backups). Claude Code chats can run on any added account through Claude Code's own `setup-token` (verified with one tiny request when added); Codex switches by swapping its saved sign-in, keeping chats, after saving the current one. OMP, Hermes and Pi keep their native multi-account handling; Pi's extension can be installed through Pi on request. When a plan limit is near or reached, a short bar under the message box offers another account, a backup app (a new chat carrying the latest result) or continuing the same chat when the limit resets; Ask (default), Automatically or Don't switch, separately for chats and goals. Continuing at reset runs while AURA is open, or through the system scheduler even when it is closed. Secrets stay in OS-protected storage.
- Opted-in usage alerts (plan limit at 90%, monthly budget at 80% and 100%) are checked after every reply instead of only while Usage & spend is open, and say which limit and when it resets.
- A small usage gauge beside the model shows the chat's app plan limit (or context, when the app reports no limits) and changes color as it fills. Hover lists each window, its reset and when it was observed; click shows this chat's context, tokens and cost (charged or estimated) with a link to Usage & spend. Codex limits refresh in the background through its free account read; Claude's arrive with each request. Claude and Codex chats now record context size during live runs.
- Plan limits: when the connected app's 5-hour, weekly or other window is at 90% or more (or reached), a note under the message box says so and when it resets. Claude reports every window (5-hour and weekly) with readable names, attached to the signed-in account in Usage & spend and kept as last known; Codex limit updates during a request are used the same way. Claude's "limit reached" refusals show the usage-limit message.
- Claude goals record Claude Code's own verdict (completed, reason, tokens, time) from its session transcript when the live stream omits it, instead of always asking for review.
- Claude usage reports the turn's final totals; per-message snapshots had shown only a few output tokens.
- Claude activity is labelled by what each step did (command, file, search pattern, sub-agent) with parent and child steps kept apart, and a finished request no longer says background work is running. Plan-mode approvals show the plan.
- Claude Code can read AURA's own guidance and helpers without asking at the start of every chat (`--add-dir` for the product folder); commands and edits still follow its permission mode.
- Apps that do not report a default effort (such as Claude Code) offer **App default** and send no override, instead of silently choosing Low.
- Approval cards show the exact command, file or address an app wants to use, open while waiting; AURA's own setup messages are no longer replaced by a generic error. Model names stay readable after a reload.
- `CONTEXT.md` advises a file for non-English text: Windows PowerShell 5.1 turns such characters into `?` when piping.
- On Windows, npm-installed AI apps that ship a native program (current Claude Code) launch it directly instead of through a PowerShell script that execution policy can block.
- Codex connections default to the effort configured in Codex instead of the model's built-in default. Model names display as the app reports them.
- While a request runs, its status appears once; command activity is labelled with the command it ran and its exit code when it fails.
- `enter.py` prints a compact result by default (about a third of the previous size) and states its boundary once; `--verbose` keeps the full form. Script hints name the helper rather than guessing a `python3` interpreter, and guides use `python`.
- Docs: `BEGINNERS-GUIDE.md` is merged into `START-HERE.md`; the operator guide, deployment, attachment, glossary, branding, public-distribution and Innovation Exchange guides move under `docs/`. Tests no longer pin guidance wording.
- A started chat request now runs as an explicit `ChatRun` (`scripts/workspace_chat_run.py`) instead of closures over twenty captured locals, halving `_start_chat`.
- The visual workspace's HTTP layer moves to `scripts/workspace_http.py`. When the server runs as a script, helpers share the running module instead of loading a second copy.
- Keep covered chat controls out of keyboard and screen-reader navigation on workspace pages, and send Skip to content to the visible page. Describe unclassified native failures without incorrectly claiming the app never connected.
- Connect to Hermes’s native desktop/TUI gateway where available, with native commands, approvals, evaluator-owned goal continuation and confirmed completion. Keep ACP available for older installations and explicit ACP-only settings.
- Preserve normalized native goal assignments and completion contracts without storing AURA’s context as the goal. Reject control through an older assignment when native criteria change.
- Discover native commands in the composer and expose additional ACP select settings in the existing model picker, using exact native IDs and acknowledgements before work.
- Release settled native processes after ten idle minutes while retaining goals, background commands, provider work and pending input; resume saved native conversations on demand.
- Support connection-specific environments for native profiles and account configuration. Add opt-in standard ACP client file and command services without another runtime dependency.
- Check native client portability in the six-platform download workflow, and document supported execution paths and remaining native-service boundaries.
- Keep native account/profile environments consistent during refresh, discovery, usage and task operations. Preserve the selected Hermes profile for saved goal controls and guard changed native criteria before work starts.
- Count Hermes cumulative usage once across replies and reconnections, and close client terminals safely when cancellation races with process creation.
- Apply Hermes provider/model choices through its native model selector, then apply effort, so new chats do not send qualified IDs to the wrong provider or lose their reasoning choice.
- Keep the model picker beside Send at desktop and phone widths. Show the source/current workspace directly under the Share or import title on every tab.
- Honor custom ACP permission modes named full or yolo, and handle native configuration notifications arriving before session loading completes.
- Preserve native output images when refreshing history and read inline images reported by ACP history.
- Release settled native connections when their chats are archived, while preserving pending native work.
- Delay automatic updates while an idle native connection has a pending interaction or provider work.
- Observe idle OMP goal changes and prevent an older saved goal from controlling a replacement native assignment.
- Namespace AURA composer shortcuts with /aura- so native command names are not intercepted as AURA actions.
- Explain unsupported native steps in plain language and keep protocol details in troubleshooting diagnostics.

## v0.3.0 — 2026-11-05

- Keep native conversation processes connected between messages, preserving process-local state and grants. Preserve native background-work settlement, scoped cancellation, and clean shutdown without adding an Aura execution loop.
- Use native ACP for interactive Hermes and Antigravity chats: app-reported models and permission choices, exact approvals, forms, safe sign-in links and output images. Compatible custom ACP agents use the same transport. Explicit Antigravity auto mode retains its existing headless route.
- Add Continue with another AI through the existing composer and model picker. Prepare an unsent draft with one pinned public reply, current text, project and eligible shared goal; preserve native conversation and permission boundaries. The API and CLI share the same operation.
- Avoid repeating unchanged Aura setup guidance on every native message. Use linked project folders for new chats while preserving existing chats' native directories. Keep the current layout and display native output images through the existing file viewer.
- Fix Pi startup settlement ordering, permit native Hermes model changes, retain idle native interactions, redact native display metadata, and distinguish context-window usage from billed tokens.
- Validate real two-message, same-process file-tool workflows on installed Codex, OMP, Pi, Hermes and Antigravity. Claude lifecycle is covered by subprocess fixtures; Claude is not installed on the validation machine. Native profile, protocol and desktop-provider differences remain explicit in the continuity guide.

## v0.2.6 — 2026-11-05

- Add native chat goal execution through supported harness connections, separate from shared workspace outcomes. Codex and OMP report native goal status and budgets; Claude and Antigravity use native goal commands with completion review. Custom harnesses can provide a goal adapter. Pi and Hermes retain goal context when their current connection cannot control native goal mode.
- Add chat pins, persistent projects (including empty projects), optional project folder shortcuts, and one searchable project picker in chat details and the composer. Keep Pinned, Projects and Recents collapsible; preserve the compact sidebar rail in smaller desktop windows.
- Unify workspace search into a labeled, filterable result list with preserved search navigation, activity dates, shared favorites, and separate archive/recovery access. Keep tools and plugins discoverable in the Library without presenting unusable search actions.
- Make chat permissions and model choices use nearby popovers, simplify user-facing language, align favorites and goal actions, and show readable errors while retaining troubleshooting details.
- Repair native transcript refresh and conversation recovery, synchronize shared goal lifecycle operations, and harden memory persistence, workspace isolation and portability. Reuse one dedicated business-context chat instead of placing context requests into an unrelated conversation.

- Preserve the current file and source workspace when opening sharing from Assets, file lists, or linked folders; retain preselection during refresh and reuse saved linked-file selections. Put Share or import beside Preview/Edit, move the copyable path beneath the title, and use Cancel for discarding edits across file types.

- Simplify file actions with one external-editor selector, general Download copy beside Save, reviewed imports, separate sharing, and a single clickable location row. Export pending edits without changing workspace files.

- Use a consistent Edit action and show original-file availability in the save picker, including an explicit read-only option for protected sources.

- Add one local file panel for text/Markdown and CSV/TSV editing, image crop/rotate/resize, PDF viewing/search and streamed media. Share conflict-aware file saves, tracked versions and copies between API and CLI; preserve managed originals and navigation drafts.
- Offer default-app/optional LibreOffice opening and a clear manual Google editing handoff with imported versions. Document bundled components and licenses through Settings and the component manifest. Bundle browser widgets locally and load only the editor in use; exclude development dependencies from distributions.

- Reconnect active chats, history and browser drafts automatically after a verified workspace relocation or explicit missing-folder repair. Preserve independent workspaces and external native projects; offer in-place reconnection for older copied chat settings.
- Scope recovery displays by workspace so retained originals and relocated copies cannot overwrite each other. Continue Pi history through its native project fork when needed, honor native project folders for execution/usage, override Hermes/OMP's saved-folder restoration, and reject unexpected Codex resume IDs.

- Simplify chat details into a single metadata line, group Archive beside Open chat, and remove redundant helper text. Show the full saved latest request when no summary exists, retaining compact list previews without native or model requests.

- Keep message drafts editable when a saved chat belongs to an older workspace folder; explain blocked sending and carry the draft into a new chat here. Preserve prepared skill drafts across reloads and remove misleading wait cursors on disabled controls.
- Add reversible chat archiving through sidebar chat options, with Recent and Archived lists. Preserve native history, saved displays, drafts and usage; working requests cannot be archived.

- Move workspace selection into the sidebar header beside its collapse control. Make Add existing easier to find and keep recent-chat actions visible while scrolling.

- Submit selected feedback through the Aura website using the existing ViralTrac account. Review public feature text and keep diagnostics/attachments private; no email, download or separate account service.
- Add a compact existing-native-chat picker beside Recent chats, with up to five unregistered sessions, exact-ID lookup, source/destination preview and duplicate-safe registration. Preserve native session ownership and project routing.
- Check idle chats for cheap local transcript changes when returning or foregrounding the tab. Refresh only when changed, retain drafts/scroll, and keep manual refresh for remote or unsupported stores.

- Simplify Settings and report preparation: one technical-details choice, attachments below the description, a Submit action, workspace reload beside the version, quick setup first, and profile/name fields side by side. Remove the Help entry and redundant explanatory copy.

- Reuse formatted conversation history during live progress, and reuse unchanged saved records through metadata revision checks. Keep explicit reloads and completed-work inventory refreshes able to pick up external edits.
- Reuse recent file/library discovery, read file inventories outside the chat-control lock, and remove the fixed discovery cutoffs. Render saved files progressively with Load more; search covers the full discovered metadata. Offer bounded file API pages for custom clients.
- Add bounded local request/render performance summaries and an on-demand Settings report form for troubleshooting or feature requests. Include reviewed computer/app/connection details, optional capability names and explicitly selected attachments. Submit currently prepares a local report only; no email, issue submission or download flow is enabled.

- Keep Usage & spend on the selected chat while marking every running chat. Show reported in-flight totals without recording provisional receipts; preserve unknown values and label partial totals.
- Protect usage/history refreshes from workspace changes and newer chat activity. Read native chat history outside the UI lock, retain fast cached browsing, persist refreshed usage, and reuse one Codex account connection per refresh.
- Reduce idle/background polling, coalesce sidebar and usage reads, refresh live usage only while visible, and wake selected-chat polling when returning to the tab. Retain active-work progress, notifications and update edit guards through the existing local API.

- Show shared model favorites first in the compact chat picker. Search the owning app’s full model list, star/unstar from results, and share those choices with the existing AI settings picker.
- Keep personalization requests in one reusable, business/workspace-scoped chat. Opening prepares a draft without submitting AI work or changing an ordinary chat’s draft.
- Align chat status and Usage & spend, keep Aura beside the workspace name with the sidebar collapsed, and give all modal surfaces the same subtle darkened/blurred backdrop. Keep tool pages and contextual panes nonmodal.

- Refine the conversational UI with text-only Aura branding, reversible sidebar controls, aligned tool pages, consistent close/back controls, and full-page sharing and updates. Keep sharing actions and a copyable workspace location in a stable footer.
- Consolidate profile, personal pictures, appearance and custom-layout guidance under Settings. Place notifications beside the profile, keep Usage & spend at the bottom right, and distinguish saved-data reload from native chat refresh.
- Restore saved chat displays immediately and refresh native history only when requested. Cache successful native refreshes and hide Windows metadata/cleanup subprocesses.
- Add per-chat model and effort selection without changing other chats or global defaults. Keep the owning app fixed, protect pending choices, and require a new Hermes session where its CLI cannot change startup options. Treat stopped Hermes gateway outcomes as needing a check before continuing.

## v0.2.5 — 2026-10-31

- Make the standard interface a conversational workspace with a persistent sidebar, readable chat area, contextual file/memory panels and responsive navigation. Use restrained warm surfaces, clear typography and coordinated light/dark themes.
- Run independent conversations concurrently through the existing native adapters. Pin each request to its workspace, business, connection, model, effort and Stop handle; retain background progress while navigating.
- Preserve per-chat drafts and scroll position, restore live requests without resending, and require an explicit outcome check after an interrupted process. Keep restart, relocation and updates guarded during work.
- Add workspace search, selected file references, optional personal greetings, appearance preferences, keyboard navigation and safe diagnostics. Keep custom views on the same local API and preserve standard-view recovery.

## v0.2.4 — 2026-10-31

- Add local preparation for the Aura Innovation Exchange: selected reusable files and methods, portable public metadata, and attached community terms/source notices. Keep business records private and publication separate from local export.
- Open the hosted community catalog from Sharing and the library. Discover/import both existing package families, choose a subset with required supporting materials, and use the existing review, local-copy, conflict and undo behavior.
- Clarify community rights: free sharing/adaptation and business use with credit; paid services remain allowed; contribution access/resale fees require separate permission. Preserve Aura's source-available runtime restrictions.

- Add stable, editable AURA chat titles and short evolving descriptions with current progress and next steps. Descriptions use native metadata or the existing AI reply, with no separate automatic summarization call.
- Order chats by recent activity; show description freshness, saved status and app/model details. Refresh native history without changing the active conversation, and keep older descriptions visibly uncertain when later activity is not summarized.
- Keep chat metadata in machine-local settings, separate from business memory. Preserve user-chosen titles and hide bounded description metadata from the AURA conversation display.

## v0.2.3 — 2026-10-30

- Added separate Workflows, Recipes, Skills, Tools, and Plugins in one searchable library. Include existing Playbooks as complete guides under Workflows; group shared skills and service actions while retaining their actual versions, requirements, and native app connections.
- Discover capabilities through known local files, installed package metadata, and supported native catalogs. Distinguish installed, configured, reported, and locally found items; retain earlier results marked Needs refresh when a catalog check fails. Keep distinct non-English service names separate.
- Save business-specific library favorites and recently chosen items with portable workspace preferences. Prepare a request uses readable titles and instruction locations, preserves unsent drafts, and never sends automatically or silently installs, changes apps, or tests a paid service.
- Improve home and full-view search for business memory, saved files, and recurring tasks. Keep media-type filters, consistent Open labels, bounded collections, compact schedule rows, frequency labels, and pause visibility controls.
- Create and adjust recurring tasks through an isolated operation so the main conversation and selected model remain intact. Read back native tasks before confirming saves; show native last-run information and Hermes saved results where available.
- Protect the current workspace from late state, conversation, file, and library responses. Improve shared layout alignment and scrolling while preserving local-first files, direct native-app/CLI use, and the existing customizable interface.

## v0.2.2 — 2026-10-29

- Added quiet version notices, release notes, Update now, Later, and Skip this version through the existing local interface. Notify me is the default; automatic updates are optional and wait until idle.
- Combine startup and update preferences in Settings → Startup & updates. Verified native bundles install separately, reopen the same workspace, preserve customizations, and retain the previous app for recovery.
- Keep credentials, business data, custom views, and native AI apps separate from product updates. Source/customized installations and incompatible workspace changes use manual guidance.

## v0.2.1 — 2026-10-28

- Added a compact Usage & spend panel with subscription quota windows, masked account history, API balances/allowances where available, and Chat/Today/Month token and cost totals. Distinguish recorded workspace activity from account-wide provider reporting and keep unknown values unavailable.
- Reconcile confirmed provider identities across apps without double-counting shared accounts. Keep distinct accounts separate and offer reversible, user-confirmed account links when a native connection omits identity.
- Show cache reuse and estimated context for the main chat plus up to four recent chats. Prefer observed retention; clearly label fallback OpenAI/Gemini cache windows as reference estimates with their assumptions. Add optional manual Keep warm attempts in the same native chat without automatic pings or model/account switching.
- Add optional quiet quota/budget alerts through the existing notification bell. Keep receipts, masked account snapshots, alert preferences and cache estimates local to the machine, outside portable business memory and credentials.
- Give subscription providers, APIs, cache/context and token costs consistent expanded and compact views. Show all three usage periods together, keep budget controls compact, and place Keep warm beside the chat details without disturbing metric alignment.
- Preserve portable workspaces, native-app/CLI use, provider choice and customizable visual files. Availability of quotas, balances, pricing and retention metadata still depends on each native app/provider; estimates are not a complete billing ledger or a cache-retention guarantee.

## v0.2.0 — 2026-10-28

- Find existing AURA work in recent and common locations, preview older folders, and reuse the last workspace across product downloads. New visual workspaces default to Documents/AURA Workspaces, with a choice of another location.
- Bring scattered workspaces and project folders together through a review, a verified copy, and an explicit choice to keep businesses separate or combine them. Preserve current business information, source records, conflicting versions, project structure, and file references without deleting originals.
- Added optional cleanup through AURA Recovery, restore controls, and opt-in retention. Changed files, exclusions, unresolved dependencies, and an unavailable or altered result block unsafe removal. Recovery keeps originals until the user chooses otherwise by default.
- Carry portable appearance, model favorites, linked locations, and workspace-owned custom views across copying and backups. Include permitted linked files when requested, repair relocated references, and leave native chats, account keys, and scheduler ownership with their apps.
- Added optional Start AURA when I sign in, reuse of the running visual workspace, and guarded restart/quit controls. Added schedule discovery for supported Pi schedule-prompt jobs and Google Antigravity sidecars alongside Codex and Hermes inventories; direct edits remain limited by each host.
- Improved natural-language labels, shared form spacing, expanded-section layout, checkbox/button spacing, sticky navigation, and workspace dropdown colors in light, dark, and system appearance.
- Keep native-app and CLI use available through the same file-based guidance and organization helpers. Bundled downloads retain private Python and required libraries for all six OS/processor targets.

## v0.1.17 — 2026-10-27

- Added app-specific installation/sign-in guidance to the existing connection screen. Existing working connections continue normally; setup never installs a provider or sends an AI request silently.
- Drain bounded native error output for all six adapters and redact credentials before display. Failed requests show a simple remedy, optional details, and Edit & retry without automatic resubmission.
- Save each visible request before starting its native process; keep a local recovery display across restart, including Codex failures before a native conversation exists. Native history/context remains authoritative.
- Added Open existing workspace, recent workspace locations, and Back up or restore in Settings. Opening an older installation follows its existing workspace pointer and checks readiness before switching. ZIP backups verify file hashes; restore stages and verifies bytes before copying into a new/empty folder. Originals stay in place.
- Added macOS Keychain and available Linux Secret Service keyring support for optional saved API keys. Session-only storage stays available when protected storage is unavailable or locked. Keys remain outside business files and prompts.
- Prepare scoped AURA instruction pointers for Claude Code, Pi, OMP, and Hermes while preserving existing instructions. Unknown attachment mechanisms retain explicit request guidance. Apple signing/notarization and unsupported scheduler APIs remain separate limitations.

## v0.1.16 — 2026-10-27

- Added native bundled downloads for Windows x64/ARM64, macOS Intel/Apple Silicon, and Linux x64/ARM64, with private Python, required libraries, retained third-party notices, and an Open AURA launcher. The lightweight ZIP and direct native-app/CLI use remain available.
- Pinned runtime archives and platform wheels by SHA-256. Native release builds verify relocated downloads with spaces in their paths, no system Python on PATH, Tcl resources, isolated libraries, and real first-use workspace setup before connecting an AI.
- Added a read-only, manually triggered native build matrix; build tooling and runtime binaries stay outside portable business memory. Account sign-in, models, and optional tools remain user-owned choices.
- Preserved existing AI-app interpreter precedence while making AURA’s private interpreter available as a fallback; helper requests still identify its exact path.

## v0.1.15 — 2026-10-27

- Added an optional local visual workspace for business memory, saved files/media, separate categorized Workflows and recipes, and recurring work. Native AI apps and CLI use remain fully usable without it.
- Added a guided first-use setup with workspace naming/switching, AI app selection, model discovery, provider filters, favorites, remembered per-model efforts, a short tour, and a local welcome credited to DeAngelo Scott. The optional starter asks one question and waits; setup does not automatically send model requests.
- Added native command connections for Codex, Claude Code, Pi, OMP, Hermes, and Google Antigravity, reusing host sign-in, permissions, model metadata, and saved conversation IDs. Native history is reread where exposed; Antigravity uses a labeled display copy while continuing its native conversation. Supported capabilities depend on the installed app/version.
- Added Stop, Stop & send follow-ups, public reply streaming, elapsed time, and compact activity updates. Added plain-language reply guidance and the actual Python executable for helpers; hidden reasoning and raw tool arguments stay out of the activity view.
- Added independent status checks for explicitly connected apps and actionable recovery messages for sign-in, billing, quota, model access, network, service, and file-access failures. Catalogue availability is distinguished from account entitlement.
- Added optional API-key presets and custom services with session-only storage or Windows user-encrypted storage. Credentials and machine-specific connection preferences stay outside portable business memory and release downloads.
- Added a unified view of readable local Codex/Hermes schedules, with supported native editing/pause/resume or an explicit handoff where direct controls are unavailable. Saved plans remain distinct from confirmed schedules; no AURA scheduler is installed.
- Added explicit links to existing local files/folders, organization-scoped file previews, direct workspace-name/goal editing through existing persistence, saved chats, a notification inbox, and System/Light/Dark appearance.
- Kept the interface customizable through an organization-owned copy, separate from product updates. No required cloud service, AURA account, database, frontend build, or background daemon was added.
- Extended release verification to launch the visual workspace from a fresh ZIP with isolated preferences and an external organization workspace. Public-distribution credential checks now include HTML, CSS, and JavaScript assets.

## v0.1.14 — 2026-10-24

- Added an optional tools, models, and services guide with official setup links for agents, intelligence, creative production, hosting, payments, customer work, outreach, and analytics, including Apollo and Instantly.
- Added minimal bootstrap and connection guidance: reuse existing access and preferences, consider native capability combinations, and confirm access through the first useful task where possible.
- Clarified that providers and tools remain user-owned choices, unlisted providers need no AURA registration, and the guide does not claim tested integrations.
- Added concise guidance for optional future referrals; this release includes official links only and no referral links.
- Updated the human, agent, Workflow, attachment, and distribution entry points to use the guide without adding runtime, provider, or registry machinery.

## v0.1.13 — 2026-10-24

- Respect each canonical schema's timestamp fields in generic saves, including PlatformProfile's observation-time contract.
- Validate declared source digests independently of reference route and descriptive access labels. Add optional explicit access classification and text/payload/file-byte hash targets, with warnings rather than guessed migrations for ambiguous historical evidence.
- Roll back newly created research records and evidence snapshots when bundle validation fails; preserve existing records and caller-owned files.
- Reuse shared weighted lexical discovery for saved work, including filenames and ordinary purposes; add bounded pagination and readable version/location metadata.
- Preserve linked correction impacts as existing ChangeEvents, expose pending semantic review during entry, and report generated-view freshness from canonical content rather than counts.
- Derive native knowledge sections from schema ownership; stage and verify UTF-8 views before Windows-safe replacement with rollback. Preserve human notes and authored history.
- Report unreadable canonical files alongside usable retrieval results, without treating unrelated support files as canonical records.
- Align human-note, initialization, explicit-onboarding and contribution-import sources with the shared evidence contract. Preserve exact captures, declare digest targets, accept historical bare SHA-256 hex, and allow unchanged native notes to gain missing capture metadata without changing identity.
- Document evidence-aware workspace upgrades: retain original hashes/history, recapture changed files, repair only supported metadata, and refresh generated views without automatically promoting supplied statements to verified truth.

## v0.1.12 — 2026-10-21

- Correct three existing regression assertions to expect portable forward-slash references on Windows; native path input coverage remains intact.

- Resolve explicit saved-record requests without selecting a Workflow; report unresolved IDs and retrieval errors instead of silent readiness. Entry also offers bounded literal saved-work candidates with readable titles, status and artifact pointers, and accepts the usual `--json` flag.
- Use explicit UTF-8 on shared setup, retrieval and persistence paths and portable paths in generated navigation. Improve save examples, error context and the stated scope of validation.
- Make useful progress under incomplete information the normal guidance: investigate decision-relevant unknowns, recommend with explicit assumptions, use available fallbacks, and separate delivery, implementation and later outcome measurement. Clarify representative onboarding, diagnosis and retention workflows without adding a mode, controller or required records.

## 0.1.11 — Alpha

Adds adaptable visual craft references and makes AURA's optional navigation and selective context retrieval clearer and lighter without changing AURA's operating model.

### What changed

- Added optional [conceptual and editorial image](recipes/creative/conceptual-editorial-image.md), [annotated detail and mechanism](recipes/creative/information-design/09-annotated-detail-and-mechanism.md), and [thumbnail and cover](recipes/creative/thumbnail-cover-concepts.md) references. They remain borrowable starting points for expressive, explanatory, and browse-scale visual work rather than required templates or production paths.
- Improved Playbook/Workflow discovery with deterministic lexical normalization, document-frequency weighting, complete-word matching, explicit matched terms, authored source paths, and bounded results. Discovery remains navigation help; semantic applicability, method choice, and execution remain with the active model/user/harness.
- Added one installed-aware optional recipe-menu pointer, separated primary organizational context from supporting policy/schema/authored-reference pointers, kept applicable preferences primary, and stopped bulk-loading multiple BusinessClaims when the model/user has not selected one.
- Added source links to the generated Workflow Index and removed several local false prerequisites around draft/outline/script/derivative work and Insight-before-Opportunity ordering. Existing evidence, policy, persistence, and real-world constraints remain applicable when relevant.
- Kept the changes deliberately narrow: no semantic router, confidence authority, recipe registry, mandatory recipe reading, runtime/provider integration, execution pipeline, or token/outcome guarantee was introduced. Lexical candidates can still be incomplete or noisy and are meant to be judged by capable intelligence.

### Validation

The release gate validates the source workspace, public distribution, all product-integrity and qualification suites, all named component editions, the curated full ZIP from a fresh unzip, and the separate external-organization consumer smoke test.

## 0.1.10 — Alpha

Broadens the optional creative video craft references and makes the collection easier to navigate without changing AURA's operating model.

### What changed

- Expanded the optional editorial-enhancement note with practical judgment for cutting recorded speech, preserving conversation attribution and reactions, keeping tutorial action-to-result continuity, making standalone excerpts self-contained, choosing A/B-roll and support layouts, timing and correcting captions, and treating audio problems specifically without presenting restoration as missing source evidence.
- Renamed the video recipe collection from `ecommerce-video-lookbooks` to `creative/video`, clarified the four product-oriented assemblies versus the broader optional craft notes, and repaired incoming recipe, workflow, changelog, and package links and labels.
- Kept the references borrowable and optional: no new recipe registry, schema, runtime, provider integration, mandatory pipeline, or execution guard was introduced.

### Validation

The release gate validates the source workspace, public distribution, product-integrity and qualification suites, curated full ZIP from a fresh unzip, and the separate external-organization consumer smoke test.

## 0.1.9 — Alpha

Adds optional creative identity and filmmaking references so people and capable AI can borrow more useful multimedia craft without giving recipes authority over judgment, tools, or execution.

### What changed

- Added [Creative Identity & Continuity](recipes/creative/video/notes/identity-and-continuity.md) for creating, adapting, improving, and reusing people, avatars, voices, characters, and environments. It separates recognizable anchors from intentional variation and points to the least complicated suitable production path.
- Added optional [Editorial Enhancement](recipes/creative/video/notes/editorial-enhancement.md) guidance for improving existing footage through purposeful attention, emotion, humor, graphics, cuts, captions, sound, silence, color, pacing, and identity cues.
- Added optional [Compositing & Matching](recipes/creative/video/notes/compositing-and-matching.md) guidance for perspective, scale, light, contact, occlusion, motion, image character, and simpler alternatives when supplied or generated elements meet filmed footage.
- Added two [Editorial Explainer](recipes/creative/video/notes/editorial-explainers.md) starting points: following a hidden path and revealing a hidden cause, with optional motion-graphics, audio, and storyboard references.
- Linked the new references from the recipe menus and relevant Content Synthesis Workflows. They remain optional craft knowledge outside the Playbook → Workflow → Step hierarchy; no new runtime, schema, provider integration, or mandatory production pipeline was added.

### Validation

All 35 AURA product-integrity suites passed; the qualification harness self-test passed all 4 suites; workspace validation passed with 466 Workflows and 0 errors/0 warnings; public distribution and all 9 named component-edition checks passed; the curated full ZIP passed fresh-unzip validation and the separate external-organization consumer smoke test.

## 0.1.8 — Alpha

Expands and refines AURA's optional creative recipe layer so people and capable AI can reach strong creative starting points quickly while keeping judgment, experimentation, and execution with the user/model/harness.

### What changed

- Recast the image, video, and web references as selectable, adaptable craft starting points with compact navigation and optional deeper notes; recipes remain outside the Playbook → Workflow → Step hierarchy.
- Separated the 90 image concepts and four video concepts into independently readable entries while preserving the original creative ideas, useful executions, and product-scale awareness.
- Added 32 optional recipes across four new shelves: motion graphics, shared audio, information design/presentations, and copy/messaging.
- Added optional recipe pointers to relevant Content Synthesis and Marketing Synthesis Workflows without creating a registry, prompt protocol, routing layer, or execution requirement.
- Preserved strong persuasive concepts such as generic quality contrast and pain → mechanism → relief while distinguishing verified product facts from illustrative or aspirational creative direction.
- Corrected unsupported conversion lifts, guarantees, 0ms navigation and `/llms.txt` discovery claims, exponential Hick/field-cliff language, false net-profit math, and blanket lead-capture, email-domain, booking-window, payment, and scaling defaults.
- Refined all recipe families so users/models can borrow, combine, adapt, skip, or replace them freely; recipes make no percentile, conversion, or business-outcome guarantees.

### Validation

Regenerated normal AURA navigation/checksums; workspace validation passed (466 Workflows, 0 errors/0 warnings); Workflow discovery/selection, nine component distributions, and the full 35-suite product-integrity gate passed. The release gate also validates the curated full ZIP from a fresh unzip and a separate organization workspace smoke test. No new recipe registry, schema, runtime, or execution layer was introduced.

## 0.1.7 — Alpha

Introduces the universal creative recipe layer, including studio-grade E-Commerce Image Lookbooks, Kinesthetic Video Lookbooks, and Web Design & Conversion Architecture, grounded in empirical UX benchmarks, physical optical principles, and world-class direct-response practitioner frameworks.

### What changed

- **E-Commerce Image Lookbooks v2.2:** Added 90 photographic archetypes across 6 physical product scales (< 6" micro-intimate to 12'+ mobility) governed by the 5-Block Director's Rig protocol and 16 brand aesthetic dialects.
- **E-Commerce Video Lookbooks v1.2:** Added the Bilateral Anchor (Frame 0 $\to$ Frame N) Sandwich Pipeline for zero-hallucination AI video, 180° shutter kinematics, world-model physics constraints, and the $4 \times 3 \times 2 = 24$ Atomic Modular Creative Matrix.
- **Web Design & Conversion Architecture:** Added 4 core tracks (E-Commerce Stores, Lead Generation, Brand/Corporate, Multi-Step Sales Funnels), 10 design dialects, the 7 fundamental conversion laws, Jason Fladlien's webinar closes, affiliate bridge funnels, and Wirecutter-style authority comparison review site architecture.
- **Empirical & Practitioner Attribution Directories:** Documented comprehensive references across all recipe indexes, citing empirical UX research (Baymard, NN/g, Spiegel), optical physics (ASC, Hunter/Biver/Fuqua), cognitive neuroscience (Sweller, Rizzolatti, Gallese, Peck), and master commercial practitioners (Karl Taylor, Zack Arias, Roger Deakins, Harmon Brothers, Alex Hormozi, Russell Brunson, Jason Fladlien, Nik Sharma, Cody Plofker, Dara Denney).

### Validation

The standard release gate checks all 35 product integrity suites, qualification tooling (57 real-world test cases across 5 industries), public distribution checks across 9 editions, the fresh release ZIP unpack, and external organization workspace smoke tests.

## 0.1.6 — Alpha

Simplifies AURA's setup and persistence interfaces while keeping host attachment, reasoning, tools, and execution with the active model/harness.

### What changed

- Added an idempotent setup helper that composes existing workspace and organization primitives and generates missing navigation indexes.
- Added a local readiness check for retrieval, temporary persistence/readback/cleanup, and structural validation. Host attachment remains separately owned by the host.
- Removed redundant update-type and local-key requirements from ordinary memory writes when those values can be determined mechanically.
- Preserved qualitative research confidence labels without inventing numeric precision.
- Added compact persistence results for truthful save receipts, without persistent receipt objects or mandatory Runs.
- Simplified setup guidance and corrected JSON output, missing-index recovery, and readiness failure reporting.

### Validation

The standard release gate checks product integrity, public distribution, qualification tooling, the fresh release ZIP, and an external organization workspace. New regressions cover setup idempotence, probe cleanup, persistence conveniences, and source-checkout setup failures.

## 0.1.5 — Alpha

This small patch ships the clarified AURA ↔ ViralTrac interoperability guidance added after v0.1.4. It changes documentation and persistent agent guidance only; it does not add a bridge service, routing layer, capability registry, synchronization subsystem, or new execution architecture.

### What changed

- Strengthened `integrations/viraltrac/README.md` with the combined operating model: AURA supplies durable organizational context and business operating knowledge; the active model applies judgment; ViralTrac supplies current first-party evidence and specialist capabilities where useful; durable outcomes and Learning flow back into AURA without copying ViralTrac's operational data plane.
- Clarified that AURA Playbooks/Workflows are business operating expertise while ViralTrac agent/operator playbooks are product-specific guidance for using ViralTrac surfaces. They may be composed semantically by the model and are not fixed one-to-one routes.
- Added guidance to discover ViralTrac through its current host-accessible interface, including AI-native bootstrap/MCP/tool-group metadata when available, rather than hard-coding assumed capabilities.
- Added a compact `ViralTrac when available` section to the persistent AURA Skill so future attached models understand how to use ViralTrac alongside AURA while respecting ViralTrac's current authorization, execution, evidence, and receipt boundaries.

### Product boundary

ViralTrac remains optional. AURA remains the durable organizational memory and operating-knowledge layer, not a controller for ViralTrac. The active model/harness still chooses methods and tools, ViralTrac remains authoritative for its operational data and supported actions, and only durable organizational meaning should be consolidated back into AURA.

### Validation

No Playbook, Workflow, schema, deterministic helper, canonical memory boundary, or runtime behavior changed in this patch. The standard release packaging command remains responsible for rerunning source integrity, public-distribution checks, product tests, qualification self-tests, fresh-ZIP validation, and the external-workspace consumer smoke test before the v0.1.5 release asset is published.

## 0.1.4 — Alpha

This patch release aligns the public AURA package with the current Alpha experience after v0.1.3. It does not introduce a new execution architecture or control layer; it makes setup and first use substantially easier while preserving AURA's model/harness boundaries.

### What changed

- Added **`START-HERE.md`** as the simplest human entry point for a downloaded AURA package.
- Added **`SETUP-WITH-AI.md`** so a capable AI/agent can inspect the environment, configure or reuse an organization workspace, attach AURA through the host's simplest native mechanism, initialize the organization from minimal truthful context, validate AURA-owned state, and move directly into real work.
- Kept onboarding adaptive rather than wizard-like: organization name is enough to initialize, additional questions should be asked only when they materially improve the first experience, and existing files/state/permitted research should be reused instead of making the user repeat information.
- Added contextual optional-tool guidance for capabilities such as FFmpeg, yt-dlp, HyperFrames, video-use, Manim, DaVinci Resolve, and DaVinci Resolve MCP. These remain host capabilities, not AURA dependencies or a capability registry.
- Added sparse, contextual **ViralTrac** guidance for commercial work where attribution, tracking, measurement, experiments, business data, or supported growth actions would materially improve the outcome. ViralTrac remains optional; the model should not repeatedly promote it or imply that AURA requires it.
- Updated startup/package metadata so curated distributions point users to `START-HERE.md` and preserve the AI-guided setup path.
- Refreshed the root README to reflect the validated strong-Alpha state and the new onboarding path.

### Product boundary

The onboarding additions are guidance, not a new AURA runtime. AURA still does not own provider selection, tool routing, dependency management, credentials, orchestration, scheduling, retries, or execution mechanics. The active model/harness remains responsible for those capabilities and should use its own judgment.

### Validation

v0.1.4 is intentionally a patch-level onboarding/distribution update on top of the validated v0.1.3 product baseline. No Playbook, Workflow, schema, canonical memory boundary, or execution architecture was changed by this patch. The standard release packaging command remains responsible for rerunning source integrity, public-distribution checks, product tests, qualification self-tests, fresh-ZIP validation, and the external-workspace consumer smoke test before the release asset is published.

## 0.1.3 — Alpha

This release moves AURA from architecture closure into evidence-backed Alpha use. The product architecture remains centered on organization-owned memory and reusable operating knowledge for capable AI; the work since v0.1.2 focused on proving that architecture with real business work, fixing defects exposed by that proof, and removing qualification machinery that no longer served the product.

### What changed

- Established a maintainer-only library of **57 realistic business-use cases** across **5 industries** and all **8 operating areas**. The library uses ordinary requests plus separate hidden judge guidance and is intentionally excluded from user distributions.
- Completed a representative **10-case real-work campaign**, with all **10 selected cases ultimately qualifying** after product, harness, and evaluator defects were diagnosed and corrected. This is representative evidence; it does **not** mean all 57 library cases were executed.
- Proved longitudinal continuity across fresh model contexts and later contradictory/new evidence: useful organization state carried forward and prior understanding was revised when better evidence arrived.
- Fixed a real AURA external-workspace/local-evidence defect exposed by qualification, preserving the boundary between mutable organization state and immutable product source.
- Hardened qualification observation and isolation by pinning the intended workspace, capturing the candidate-visible result as legitimate review evidence, isolating judging to the exact run, correcting duplicate detection for evolving shared artifacts, and strengthening claim-grounding review.
- Simplified qualification from first principles: removed the generated all-Workflow suite, synthetic missions/cases, semantic rubric profiles, exhaustive Playbook-coverage obligation, duplicate candidate launcher, and duplicate recovery program.
- Reduced qualification to two task modes: **real-world use cases** for primary product proof and **focused Workflow diagnostics** only when evidence points to one specific body of operating knowledge.
- Kept provider/model/harness process failures classified as execution interruptions rather than automatically turning them into AURA semantic blockers.
- Corrected the release entry point so public releases are built from the curated **full AURA edition** rather than archiving the maintainer checkout. The release builder now strips qualification/developer state, reruns source gates, validates the fresh ZIP, and smoke-tests a separate organization workspace.

### Validation

The current v0.1.3 release baseline has demonstrated:

- **466 authored Workflows** and **42 Playbooks** generated and validated with **0 errors and 0 warnings**;
- **34/34 AURA product-integrity suites**;
- **4/4 qualification-harness self-test suites**;
- a **57-case** realistic qualification library spanning 5 industries and 8 operating areas;
- a representative **10/10 qualified** real-work campaign, including longitudinal memory/evidence evolution.

The release packaging command reruns both source gates and then validates the freshly unpacked curated distribution before publication.

### Current status

AURA's first-principles architecture, source coherence, deterministic integrity, representative real-work proof, longitudinal continuity proof, and qualification simplification are now closed to a strong Alpha standard. The next phase is normal Alpha use: put AURA in real hands, observe what happens over time, and change the product only when real evidence exposes a reusable weakness that matters to users.

Alpha still means interfaces and Playbooks/Workflows may change before 1.0 when real usage earns those changes.

## 0.1.2 — Alpha

This release is the validated architecture-closure baseline for the first-principles AURA refactor. It makes the simplified AURA model the canonical product on `main`: organization-owned memory and reusable operating knowledge for capable AI, without recreating a hidden execution control plane around the model.

### What changed

- Standardized operating knowledge around the simple **Playbook → Workflow → Step** hierarchy and retired Contract-era execution semantics.
- Removed the remaining capability-ontology, routing, provider-resolution, approval, mandatory lifecycle, composition-graph, and internal handoff residue that did not belong in AURA.
- Kept reasoning, planning, tool choice, providers, orchestration, scheduling, retries, concurrency, and execution mechanics with the active model/harness.
- Tightened the canonical organization-memory boundary to **39 organization-owned object types**, with support/interface records kept outside canonical memory and reference traversal.
- Simplified durable memory semantics around facts, evidence, observations, Insights, decisions, Opportunities, Assets, measurements, outcomes, Learning, preferences, and genuine continuity.
- Removed generic semantic confidence/priority scoring where it invented precision instead of preserving evidence and uncertainty honestly.
- Simplified organization-local operating knowledge and Innovation Exchange around direct Workflow identity and Learning provenance without proposal/runtime bureaucracy.
- Cleaned component packaging so each edition ships only the operating knowledge, schemas, navigation, and user-facing documentation it actually contains.
- Regenerated the human-facing Playbook and Workflow navigation from the final authored source.
- Preserved the detailed refactor history with the `aura-architecture-closure-c233a55` tag while squashing the completed architecture update into one coherent `main` commit.

### Validation

The v0.1.2 architecture-closure baseline passed from a clean committed checkout:

- **466 authored Workflows** and **42 Playbooks** generated and validated with **0 errors and 0 warnings**;
- **34/34 AURA product-integrity suites**;
- **4/4 qualification-harness self-test suites**;
- full-distribution validation plus all **9 named component editions**;
- deterministic regeneration with a clean working tree afterward.

### Current status

AURA is ready for real users and capable AI systems to use and test as an **Alpha** product. The architecture and deterministic integrity layer are validated. The next phase is real-work product proof: whether AURA consistently improves useful business work, memory, retrieval, continuity, Learning, and later work because the organization remembers what matters.

Alpha still means interfaces and Playbooks/Workflows may change before 1.0 when real usage exposes genuine weaknesses.

## 0.1.1 — Alpha

This release closes the first-principles AURA architecture refactor and establishes the new validated Alpha baseline for real-world use and qualification.

### What changed

- Completed the first-principles simplification around **organization-owned memory + reusable operating knowledge + lightweight continuity**.
- Removed remaining legacy BusinessOS control-plane residue from authored playbooks, including runtime-event emission, internal routing/delegation, fake handoff state, and mandatory execution-lifecycle assumptions.
- Kept useful business methods while moving semantic judgment back to the capable model and execution mechanics back to the active harness/runtime.
- Simplified durable memory around direct create/update/correct/forget behavior and preserved optional one-way Run receipts only when continuity is useful.
- Strengthened organization truth, evidence provenance, unknown-vs-absent handling, customer-facing claim manifests, and organization isolation.
- Improved playbook discovery without making AURA a semantic router; candidate discovery remains bounded and model selection remains authoritative.
- Restored useful domain expertise that had been over-pruned, including contextual organic competition guidance.
- Aligned Innovation Exchange version metadata with AURA terminology and removed remaining legacy package-field mismatch.
- Removed stale qualification/test assumptions that would have recreated retired architecture, while keeping tests strict about real product invariants.
- Validated all named component distributions against the same current AURA Core and provider-neutral capability model.

### Validation

The v0.1.1 release candidate passed:

- workspace validation for **496 contracts** with **0 errors and 0 warnings**;
- **37/37 AURA product-integrity suites**;
- **4/4 qualification-harness self-test suites**;
- full/component distribution validation across current named editions.

### Current status

AURA is ready for real users and capable AI systems to use and test as an **Alpha** product. The architecture and deterministic integrity layer are validated. The next qualification phase focuses on real-work quality: whether AURA consistently improves useful business work, retrieval, continuity, Learning, and later work because the organization remembers what matters.

Alpha still means interfaces and playbooks may change before 1.0 as real usage exposes genuine weaknesses.

## 0.1.0 — Alpha

This release resets ViralTrac AURA to an honest pre-1.0 version after the first-principles architecture audit.

### What changed

- Reframed AURA around **organizational memory + operational knowledge + lightweight continuity**.
- Removed generic approval, ActionPacket, autonomy/risk-tier, provider-resolution, capability-binding, scheduler/event-runtime, and universal execution-control machinery.
- Kept AURA strict about organizational truth, evidence, provenance, business isolation, useful continuity, measurement, and Learning.
- Made Runs optional work receipts rather than a universal execution requirement.
- Kept model/harness reasoning, tools, browsing, APIs, subagents, scheduling, retries, credentials, rendering, and provider choice outside AURA.
- Simplified the front door so ordinary requests retrieve relevant organizational context and may surface a useful AURA playbook without forcing execution through it.
- Preserved component editions as the same current AURA Core plus selected domain operating knowledge.
- Separated AURA product-integrity tests from maintainer-only qualification-harness self-tests.
- Realigned qualification around one question: does AURA help capable intelligence produce truthful, professionally useful real business work?
- Removed obsolete release/test artifacts that no longer protected a real AURA invariant.

### Current status

AURA is **alpha software**. The product-integrity architecture is validated, but real-work quality, playbook/SOP excellence, retrieval, Learning, and usability are still being actively qualified and may change before 1.0.

### Version history note

Earlier `1.x` tags were pre-alpha development snapshots created before the product maturity model was corrected. They should not be interpreted as stable predecessors to a future `1.0` release. Git history remains the source of truth for those development changes.
