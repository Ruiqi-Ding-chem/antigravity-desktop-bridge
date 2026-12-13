# antigravity-desktop-bridge

[中文说明](README.zh-CN.md)

A Claude Code skill that lets Claude hand a task, or part of one, to the **Google Antigravity desktop app on Windows** and bring the answer back. The conversation appears in your Antigravity window, starts without you pressing Send, and runs on the Gemini model Claude picks (for example Gemini 4 Neon or Carbon). Use it to get a second opinion from Gemini, or to give the same task to both and compare.

> **Unofficial and at your own risk.** This uses an undocumented local interface of the Antigravity app, and Google's terms may treat it as a violation that can get your Antigravity access suspended. Read [Risk](#risk) before installing. Not affiliated with or endorsed by Google or Anthropic. Windows only.

## Risk

- **Terms of service.** Section 6 of [Antigravity's terms](https://antigravity.google/terms) treats using the service together with products Google doesn't provide, including third-party tools that access it, as abuse. Google can suspend your Antigravity and Gemini CLI access for it. This skill is such a third-party tool.
- **What is known.** The public suspension reports so far involve third-party tools that reuse Antigravity's sign-in on other machines or servers. This skill does something different: it drives the app already running on your own PC, under your own sign-in. Nothing rules this route out, though, and appeals are reportedly limited.
- **Undocumented interface.** `agentapi` has no public documentation and may change or disappear with any app update.
- **Recommendations.**
  - Don't use it with an account you can't afford to lose, such as a work or school account other people depend on.
  - Keep use light: one conversation at a time, no loops or unattended batches. The skill tells Claude to do the same.
  - If you want a supported way to script Antigravity, use Google's official Antigravity CLI (`agy`), which has a headless mode.

## What you can ask Claude

- "Ask Antigravity to check this derivation too, then compare it with yours."
- "Run this on Gemini 4 Neon with extra-high thinking."
- "Ask Gemini to summarise these three files; the folder is D:\Work\notes."
- "Follow up in that Antigravity conversation: make it shorter."

The skill only runs when you ask for Antigravity or Gemini. Claude won't use it on its own.

## Requirements

- Windows 10 or 11.
- The Antigravity desktop app, installed, signed in, and **open** while Claude uses it.
- [Claude Code](https://claude.com/claude-code).
- Python 3.8 or newer on PATH (`python` or `py -3`). Only the standard library is used.

## Install

As a plugin, from inside Claude Code:

```
/plugin marketplace add Ruiqi-Ding-chem/antigravity-desktop-bridge
/plugin install antigravity-desktop-bridge@antigravity-desktop-bridge
```

Or by hand: copy the folder `skills/antigravity-bridge` into `%USERPROFILE%\.claude\skills\`.

Then check the setup with the Antigravity window open:

```powershell
python -I "$env:USERPROFILE\.claude\skills\antigravity-bridge\scripts\agy_task.py" status
```

## How it works

- The running app keeps a small record in `%USERPROFILE%\.gemini\antigravity\daemon\` with its local port and a local access token. The script reads it and passes both to the app's own command-line client, `language_server.exe agentapi`, through environment variables only. The token is never printed.
- `agentapi new-conversation --model=<slug>` starts the conversation and `send-message` adds follow-ups. They are the same calls the app's own tools use.
- The answer, and the model that actually ran, are read from the conversation transcript in `%USERPROFILE%\.gemini\antigravity\brain\<id>\`. If the model differs from the one requested, the result carries a warning.

## Models

`--model` needs the full slug of a model that is in the app's model menu. agentapi drops anything else without an error and runs the fallback model (Hydrogen) instead. That includes short names such as `neon`, the aliases `flash`/`pro` that agentapi's help lists, internal `MODEL_PLACEHOLDER_*` ids, and models that have left the menu. The script refuses short names and known removed slugs; `--force` sends them anyway.

The default is `gemini-4-neon-high`. Slugs in the menu with Antigravity 2.39 (2026-12): `gemini-4-neon-xhigh`, `-high`, `-medium`, `-low`; `gemini-4-carbon-high`, `-medium`, `-low`; `gemini-4-hydrogen-tiered-high`, `-xhigh`. Gemini 3.8 Flash and Gemini 4 Argon were in the 2.34 menu but are gone in 2.39, so `gemini-3.8-flash-high` and `gemini-4-argon-high` now run Hydrogen. Menus can differ between plans.

To find the slug of a model in the app's menu, pick it in the app, send any message, then ask Claude to run `models`.

## Limits

- Conversations started this way have no workspace, so the skill tells Claude to give the working folder in every prompt.
- Antigravity may run commands without asking, so the skill tells Claude to state in every prompt what the agent may change.
- Antigravity records follow-ups sent through `agentapi` as system messages ("not actually sent by the user"), and its window does not show them as your message. So `send` asks the agent to open its reply by quoting the follow-up word for word, and the result carries an `echo_warning` if it didn't (`--no-echo` turns this off). `agentapi send-message --as-user` would show them as yours, but Antigravity accepts it only from its own scheduled automations. Agents have followed follow-ups so far; if one doesn't, Claude starts a new conversation instead.
- `status` adds a note when the language server version differs from the one these limits were checked on (2.40.0), as a reminder to re-check them.
- Tested with Antigravity 2.34, 2.39 and 2.40 (language server 2.40.0) on Windows 11.

## Related projects

- [codex-desktop-bridge](https://github.com/Ruiqi-Ding-chem/codex-desktop-bridge): the same idea for the OpenAI Codex desktop app. It is built on `codex exec`, which OpenAI documents for scripting.

## Development

```powershell
python -m unittest discover -s tests -v
```

The tests use made-up transcripts and a fake language server, never real ones. Issues and pull requests are welcome. macOS and Linux are not planned.

## License

[MIT](LICENSE). Google, Gemini and Antigravity are trademarks of Google LLC; Claude is a trademark of Anthropic.
