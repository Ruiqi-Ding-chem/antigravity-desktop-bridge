---
name: antigravity-bridge
description: Hand a task, or part of one, to the user's open Google Antigravity desktop app on Windows and bring the answer back. The conversation shows up in the user's Antigravity window, runs without anyone pressing Send, can be pinned to a model such as Gemini 4 Neon (High) or Carbon (High), and has the user's Antigravity skills and plugins. Use it when the user explicitly asks for Antigravity or Gemini to do, draft or check something, e.g. "ask Antigravity too", "have Gemini check this", "run it on Neon", "let Gemini and you both do it and compare", "让 Antigravity 也做一份", "用 Neon 跑一下", "让 Gemini 看看", or names a Gemini model for a subtask. Do not use it on your own initiative (it spends the user's Antigravity quota and uses an unofficial interface), for questions about Antigravity itself, or to install anything.
---

# Hand work to the local Antigravity app

`scripts/agy_task.py` in this skill's folder drives the Antigravity desktop app through the app's own local interface (`language_server.exe agentapi`). Run it with Python 3.8 or newer:

```
python -I "<this skill's folder>/scripts/agy_task.py" <command> ...
```

Use the base directory shown when this skill loaded as `<this skill's folder>`. If `python` is not on PATH, try `py -3`. Every command prints JSON.

What happens:
- The conversation appears in the user's Antigravity window under the title you give it.
- It starts at once; nobody presses Send.
- It runs on the model you pass with `--model` (a full slug), whatever the app's menu shows.
- The answer comes back to you, read from the conversation's transcript.

## Keep the risk in mind

- `agentapi` has no public documentation. Google has not said it may be used this way, and an Antigravity update can change or remove it. If a command starts failing, run `status` and tell the user rather than improvising workarounds.
- Antigravity's terms of service restrict using the service with products Google doesn't provide, and accounts can be suspended for it. The README explains this, and the user installed this skill with that in mind.
- So keep use modest: one conversation at a time, or a few for a comparison. No polling loops, no scheduled or unattended batches, no dozens of parallel conversations.

## How to dispatch

1. **Check the app:** run `status`. If `antigravity_running` is false, ask the user to open the Antigravity window. Fix anything listed under `problems` first.
2. **Choose the model.** Pass a full slug of a model that is in the app's model menu. agentapi drops anything else without an error and runs the fallback model (Hydrogen) instead. That covers short names ("carbon", "flash"), internal ids, and models that have left the menu. The script refuses short names and the slugs it knows were removed; `--force` sends them anyway.
   - Default: `gemini-4-neon-high`, the menu's "Gemini 4 Neon (High)". The script uses it when `--model` is left out.
   - `gemini-4-neon-xhigh` thinks longer. It is slower and a little better on hard reasoning.
   - `gemini-4-carbon-high` is for the hardest long-horizon work, or when the user asks for Carbon.
   - `gemini-4-neon-low` is for quick, cheap subtasks. (Gemini 3.8 Flash and Gemini 4 Argon left the menu with Antigravity 2.39, so their slugs now run Hydrogen.)
   - If the user names a model, use exactly that slug. `models` lists the known slugs and the ones that actually ran on this PC. Which models are available depends on the user's plan.
3. **Write a self-contained prompt** in a UTF-8 file and pass `--prompt-file`. The agent cannot see this conversation, so give it:
   - the goal, the inputs as absolute paths, and what you want back;
   - **the working folder, as an absolute path.** These conversations have no workspace, and shell commands start in the Antigravity install folder.
   - **what it may change, in words**, e.g. "Read only: don't modify, create or delete any files." Antigravity may run commands without asking, so state plainly which files or folders it may touch.

   Write it the way the user would brief a colleague. Leave out remarks such as "this was sent by another AI": they can colour the answer.
4. **Start it:** `new --prompt-file F --model <slug> --title "<short descriptive title>"`. The title is what the user sees in their conversation list. For anything longer than about a minute, start the command in the background (for example with your shell tool's background option) and get on with your own part.
5. **Follow-ups in the same conversation:** `send <conversation_id> --prompt-file F`. The model stays the same. Antigravity shows these to the agent as a system message ("not actually sent by the user") rather than as a user message, and the Antigravity window does not show them as the user's message either, so the user would see only the replies. `send` therefore asks the agent to open its reply with "Follow-up instruction (relayed):" and the follow-up quoted word for word. If the result has an `echo_warning`, the agent did not quote it: tell the user what you sent. Use `--no-echo` when the user doesn't need to see it. Agents have followed follow-ups so far; if one ignores or refuses a follow-up, start a `new` conversation that includes the needed context.
   Showing a follow-up as the user's own message is not possible from outside: `agentapi send-message --as-user` is refused ("can only be used by a sidecar, such as a scheduled automation", language server 2.40.0). A `new` conversation does show as the user's message.
6. **Report:** take the model that actually ran from the JSON. If there is a `warning`, it ran on a different model; say so. Give or summarise the answer, and say which conversation it is (its title in Antigravity). Treat the answer as a colleague's opinion and check it before relying on it. When comparing answers, say where they disagree.

## Command reference

- `status`: is the app running, where is the language server, which version. If it prints a `note`, the language server changed since follow-ups were last checked: re-test once, in a throwaway conversation, whether `agentapi send-message --as-user` works now and whether the model menu changed (`models`). A version change is the trigger; no periodic checks are needed.
- `models`: known slugs, slugs removed from the menu, the default, and the slugs that actually ran on this PC.
- `new --prompt-file F [--model SLUG] [--title T] [--wait S] [--force]`: start a conversation and wait for its answer (default 900 s). `--force` sends a `--model` the script would otherwise refuse.
- `send ID --prompt-file F [--wait S] [--no-echo]`: follow up in the same conversation; the agent quotes the follow-up first unless `--no-echo`.
- `read ID [--all]`: show the last answer, or every turn.

If the wait runs out, the result says there is no answer yet; `read ID` picks it up later. The app's local access token goes only into the child process's environment. Never print it or put it in a prompt.
