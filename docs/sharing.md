# Sharing a session

The share button in the header makes a read-only copy of the session you're looking at and gives it
its own link. Whoever has the link can read that copy without logging in. Everything else still
needs the login.

By default a copy is a snapshot. Messages sent after you make it never show up in it, and editing or
deleting the session doesn't change it. Choose **Live** and the page also keeps up with the session: new
messages appear as they happen (see [Live links](#live-links)).

## Where copies are kept

Sharing works with no setup. Having the button makes no link: a link exists only once someone clicks
share and creates one. Copies are saved in `$XDG_STATE_HOME/oko-tail/shares`
(`~/.local/state/oko-tail/shares` when `XDG_STATE_HOME` is unset). oko's tail creates that folder, mode
700, the first time someone makes a link.

- **Somewhere else:** set `OKO_TAIL_SHARES` to a folder the user running oko's tail can write to.
- **Off:** set `OKO_TAIL_SHARES=off` (`0`, `false` and `no` work too). The share button and the `/s/`
  links are gone; copies already saved stay on disk until you delete them.

`python3 oko-tail.py --check` shows the folder on its "share" line, or `off`.

With Docker, the image keeps copies in `/state/oko-tail/shares` and declares `/state/oko-tail` as a
volume. The supplied [compose.yaml](../compose.yaml) names that volume `oko-tail-state`, so links survive
`docker compose pull` and `up -d`.

If oko's tail does its own login (basic auth) or has none, that's all. If your reverse proxy does the
login, it also has to let the links through; see below.

## Make a link

1. Click the share button. The preview is the page your link will show.
2. Give it a title, and choose whether to include tool steps (tool calls, their output and the agent's
   thinking) and setup messages (everything before your first message, plus notes from jobs and other
   agents). Switch **Live** on if the page should keep up with new messages.
3. Hover a message and click **leave out** to drop just that one.
4. Click **Create link**.

**Read the preview before you create the link.** Tool output can hold file paths, host names or worse,
and nothing is redacted for you.

**Shared links** in the same dialog lists every link in the folder, with a button to copy it or turn it
off. Turning one off deletes the copy. People who already opened it may have saved it.

## Live links

A live link shows the copy you previewed, then streams every message that arrives after it, with the same
choices applied: tool steps and setup messages (job and gate notes, other agents' DMs, notices) stay out
if you left them out, and system prompts never go out. The page shows a **Live** marker, and a viewer who
has scrolled up gets a "new steps below" button instead of being dragged down. It can't send anything:
the page has no message box and no controls, and its one request is to read the stream.

The stream (`/s/<id>/events`) serves only that link's own session and the rows built through its saved
choices, read-only. Messages you left out by hand before creating the link are out of the copy; messages
that arrive later can't be picked one by one. If you want to curate, use a snapshot.

Turning a live link off ends its open streams within a second, and its page then reads "This link was turned
off". Each open stream holds a thread, so oko's tail refuses new ones past 100 at a time (the viewer sees
"Reconnecting" and tries again).

## What a copy holds

Your messages, the agent's replies and, if you include them, its tool steps. System prompts, context
summaries, other sessions and tool images are never included. Images attached to a message are saved
inside the copy; images that only exist at a web address are left out.

Your own messages are labelled *you* unless `OKO_TAIL_OWNER` gives you a name.

## Letting links through a login proxy

Links look like `https://agent.example.com/s/<32 characters>`. Let exactly that path skip the login, for
GET requests only. A live link also needs `/s/<32 characters>/events` (a second rule, below). And:

- **Strip the login header** (`OKO_TAIL_AUTH_HEADER`) from these requests, as you do everywhere else. Without
  that, a visitor could send their own.
- **Forward the path you matched**, not the raw one. Proxies compare a cleaned-up path, so
  `/rows/../s/...` can match a rule for `/s/`. oko's tail refuses paths like that too.

With Caddy and a forward-auth login that sets `Remote-User`:

```caddyfile
agent.example.com {
    request_header -Remote-User

    @share {
        method GET
        path_regexp share ^/s/([A-Za-z0-9_-]{32})$
    }
    handle @share {
        rewrite * /s/{re.share.1}?
        reverse_proxy 127.0.0.1:9120
    }

    # live links only: the stream. The query carries where the page ends, so keep it.
    @live {
        method GET
        path_regexp live ^/s/([A-Za-z0-9_-]{32})/events$
    }
    handle @live {
        rewrite * /s/{re.live.1}/events?{query}
        reverse_proxy 127.0.0.1:9120
    }
    handle {
        forward_auth auth.example.com {
            uri /verify
            copy_headers Remote-User
        }
        reverse_proxy 127.0.0.1:9120
    }
}
```

## How a copy is kept apart

The link's id is 192 random bits. The page is one self-contained document: its content security policy
blocks every request it could make and puts it in a sandbox with an origin of its own, so it has no
access to your login or the live page. (A live link's page may also read its own host, and that host only
answers `/s/<id>/events` without a login; the browser sends no cookies from the sandbox.) It's sent with `noindex`, `no-referrer` and `no-store`.
