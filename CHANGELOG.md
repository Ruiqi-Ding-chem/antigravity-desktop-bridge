# Changelog

## 0.1.0 (unreleased)

First public version.

- `new` starts a conversation in the Antigravity desktop app, pinned to a full model slug (default `gemini-4-neon-high`), and waits for the answer. A warning appears if a different model ran.
- `send` follows up in the same conversation; `read` shows the last answer or every turn.
- `status` and `models`.
- Tested with Antigravity 2.34 (language server 2.34.0) on Windows 11.