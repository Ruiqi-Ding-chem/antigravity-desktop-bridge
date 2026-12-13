# Changelog

## 0.1.2 (unreleased)

- `send` asks the agent to open its reply by quoting the follow-up word for word, because the Antigravity window does not show follow-ups as the user's message. The result carries an `echo_warning` if the quote is missing; `--no-echo` turns this off.
- Found that `agentapi send-message --as-user` is refused from outside ("can only be used by a sidecar, such as a scheduled automation", language server 2.40.0).
- `status` adds a note when the language server version differs from 2.40.0, the version these limits were last checked on.
- Tested with Antigravity 2.40 (language server 2.40.0).
- The Chinese README is removed; the README is English only, so there is one description to keep up to date.

## 0.1.1 (unreleased)

- Found why runs landed on Hydrogen: agentapi honours `--model` only for models in the app's model menu, and silently runs the fallback model for anything else.
- `new` now refuses short names (`neon`, `flash`, internal ids) and slugs known to have left the menu (Gemini 3.8 Flash, Gemini 4 Argon, removed by Antigravity 2.39). `--force` sends them anyway.
- The model-mismatch warning now says the model is probably not in the app's menu. `models` also lists removed slugs.
- Known slugs updated for Antigravity 2.39 (language server 2.39.0).

## 0.1.0 (unreleased)

First public version.

- `new` starts a conversation in the Antigravity desktop app, pinned to a full model slug (default `gemini-4-neon-high`), and waits for the answer. A warning appears if a different model ran.
- `send` follows up in the same conversation; `read` shows the last answer or every turn.
- `status` and `models`.
- Tested with Antigravity 2.34 (language server 2.34.0) on Windows 11.