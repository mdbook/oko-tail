# Features

![oko's tail in the shelf-dark theme: a question, its tool step with terminal output, and a markdown reply with a list, a table and a code block](screenshot.jpg)

- **A transcript organized by turn.** Your message, the agent's steps folded underneath, then its
  reply. Tool output renders as a terminal, JSON as tables, and markdown with syntax-highlighted code.
  File edits (`patch`, `write_file`, memory replaces) show as a colored diff with the path and +/− counts.
  Some tools get their own result view, keyed by tool name in a small registry (`RESULTS` in
  `web/view.js`): `web_search` reads as a list of hits (linked title, domain, snippet) and
  `web_extract`/`fetch` as page title, URL and folded text. Only http(s) URLs become links. Output the
  agent wraps in an untrusted-content banner shows a small badge with the banner text on hover. A tool
  without a renderer, or a result shape its renderer doesn't recognize, keeps the generic view. To add
  one, map a tool name to a function that returns `{node, plain, used}`, or `null` to fall back.
  Each turn's tally names its slowest tool call when one dominated.
- **Nothing is lost to trimming.** Long messages, reasoning and tool args are clipped to keep the page
  readable (`--width`, see [Configuration](configuration.md)). A clipped one has a "show full" toggle
  that swaps in the full text in place, in the same style, without another request or a second copy.
  A clipped queued message shows its full text in a tooltip instead, so the one-line queue stays compact.
- **Live progress.** Turns sent from the page stream token by token: reasoning, reply text and the
  current tool. Turns started anywhere else (a chat platform, cron, the CLI) appear step by step, with
  a status line showing whether the agent is waiting on the model or running a tool, and with the
  optional [progress plugin](plugins.md#live-progress-for-turns-you-didnt-send) they show thinking and writing
  live too.
- **An activity indicator in the logo.** The fox tail dozes while waiting on the model, sways while
  thinking, wags during tool calls, flicks while writing and curls up while the context compacts.
- **A message queue.** Anything you send while the agent is busy waits above the input box. You can
  edit or remove it, *steer now* to add it to the running turn, or *interrupt* to stop the turn and
  send it immediately. Queued messages survive a reload and go out one at a time.
  The main session's backend queue is also shown; a failed poll keeps its last snapshot marked stale.
  Steers (including a typed `/steer`) stay on the page as **application unconfirmed** receipts through
  Stop, reconnects and reloads. They're never resent automatically, since neither the receipt nor the
  queue proves the agent applied the steer. Check the transcript before dismissing a receipt or sending
  it again by hand. Image messages can't steer.
- **Stop any turn.** Stop (or `Esc` `Esc`) uses the agent's own `/stop`, so it works on any turn in
  the main session, wherever it started. Without the [command socket](plugins.md#the-command-socket), it works
  on turns sent from the page.
  **Interrupt** (or `Ctrl`/`Cmd` + `Esc` `Esc`) also works when only the backend reports busy. It requests
  cancellation by run ID, or falls back to the command socket, and reports acknowledgement or failure.
- **A capable input box.** Drafts survive a reload, ↑/↓ recall earlier messages, images can be pasted,
  dropped or attached, and slash commands and skills autocomplete.
- **Scrolling that stays out of your way.** The view follows new steps only while you're at the
  bottom. Scroll up to read and it holds its place, with an "N new steps below" button to jump back.
- **An image viewer.** Click a picture in the transcript to open it in the page. `←`/`→` step through the
  message's images, `Esc` or a click outside closes it, and **Open original** opens the file in a tab. It works
  on shared links too.
- **Copy buttons** on replies, reasoning, tool calls and code blocks.
- **Context and usage** (click the usage line, or press `t`): the Context tab shows window occupancy,
  room until auto-compaction, category estimates, expandable context-file details, active messages
  by kind, and the largest messages (click one to jump to it). The Session totals tab holds lifetime
  throughput, cost, model switching, and tool activity over the last week. Refresh reads a new
  snapshot without changing tabs. Close with the close button, Escape, or the background.
  The panel follows every theme, including frost's light and dark variants.
  A `~` and an Estimated label distinguish an estimated context count from last reported prompt usage.
  Hermes can return a transcript estimate without a window limit; no percentage is invented.
  Category and message estimates can differ from reported usage. Loaded context files are already
  part of the system prompt; shortened, skipped and unavailable files are labelled individually.
  Missing or delayed details show a status message; use Refresh after the current turn to try again.
- **What the agent keeps** (the folder button, or press `b`): its memory notes, what it knows about
  you, its skills (open one to read it), cron jobs, and memory or skill writes staged for your
  approval, read straight from `$HERMES_HOME`. With the [command socket](plugins.md#the-command-socket),
  staged writes approve or reject in one click, and when a shell command has been waiting a while
  a bar above the input box offers the agent's own `/approve` (once or for the session) and `/deny` (turn it off with `OKO_TAIL_APPROVE_BAR=off`). "Always" stays a typed command on purpose.
- **Share a session** as a read-only snapshot, or a live read-only page that keeps up with new messages, at its own link, with a preview first. No link exists
  until you make one; `OKO_TAIL_SHARES=off` removes the button ([Sharing](sharing.md)).
- **Navigation and notifications.** A session switcher, search across the whole session, compaction
  markers, labels on failed turns, and a desktop notification when a reply lands. The browser tab
  follows along too: the title carries the status line and the icon gets a dot (amber busy, blue
  compacting, green unread reply, gray offline).
- **Four themes**, cycled with `f` and remembered per browser: **shelf at night** (the default),
  **shelf** (tan paper and a Bookerly-style serif, set like an e-reader), **frost** (frosted glass
  with falling snow, light or dark to match your system) and the original dark theme.
- **Keyboard shortcuts** for everything: `j`/`k` between turns, `s` steps, `/` search, `c` compose,
  `f` theme, `t` tokens, `b` memory and skills, `g`/`G` top and latest, `Esc` `Esc` stop, `?` for the full list.
- **Built-in login**, optional: HTTP basic auth or your proxy's forward auth (see [Security](security.md)).
- **Mobile-friendly.**

<table>
  <tr>
    <td width="50%"><img src="busy.jpg" alt="A turn in progress: the live row shows the agent thinking, Stop is visible, and a queued message waits above the input box with steer now and interrupt"><br><sub>Mid-turn: live thinking, Stop, and a queued message</sub></td>
    <td width="50%"><img src="theme-shelf.jpg" alt="The shelf theme: tan paper and a serif reply"><br><sub>shelf</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="theme-frost.jpg" alt="The frost theme, dark: frosted glass panels with snow falling behind the transcript"><br><sub>frost</sub></td>
    <td width="50%"><img src="theme-default.jpg" alt="The original dark theme"><br><sub>the original dark theme</sub></td>
  </tr>
</table>
