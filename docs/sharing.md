# Sharing a session

The share button in the header makes a read-only copy of the session you're looking at and gives it
its own link. Whoever has the link can read that copy without logging in. Everything else still
needs the login.

A copy is a snapshot. Messages sent after you make it never show up in it, and editing or deleting the
session doesn't change it.

## Turn it on

Sharing is off until you give it a folder to save copies in. The user running oko's tail must be able
to write there:

```bash
mkdir -m 700 ~/oko-tail-shares
export OKO_TAIL_SHARES=~/oko-tail-shares
python3 oko-tail.py --check      # the "share" line should say ok
```

With Docker, mount a writable folder next to the read-only one and set `OKO_TAIL_SHARES` to its path in
the container.

If oko's tail does its own login (basic auth) or has none, that's all. If your reverse proxy does the
login, it also has to let the links through; see below.

## Make a link

1. Click the share button. The preview is the page your link will show.
2. Give it a title, and choose whether to include tool steps (tool calls, their output and the agent's
   thinking) and setup messages (everything before your first message, plus notes from jobs and other
   agents).
3. Hover a message and click **leave out** to drop just that one.
4. Click **Create link**.

**Read the preview before you create the link.** Tool output can hold file paths, host names or worse,
and nothing is redacted for you.

**Shared links** in the same dialog lists every link in the folder, with a button to copy it or turn it
off. Turning one off deletes the copy. People who already opened it may have saved it.

## What a copy holds

Your messages, the agent's replies and, if you include them, its tool steps. System prompts, context
summaries, other sessions and tool images are never included. Images attached to a message are saved
inside the copy; images that only exist at a web address are left out.

Your own messages are labelled *you* unless `OKO_TAIL_OWNER` gives you a name.

## Letting links through a login proxy

Links look like `https://agent.example.com/s/<32 characters>`. Let exactly that path skip the login, for
GET requests only, and:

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
access to your login or the live page. It's sent with `noindex`, `no-referrer` and `no-store`.
