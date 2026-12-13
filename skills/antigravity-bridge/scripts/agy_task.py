"""Hand a task to the Google Antigravity desktop app on Windows and bring the answer back.

Unofficial. It uses the app's own local, undocumented interface (`language_server.exe agentapi`), so a
conversation appears in the Antigravity window, runs without anyone pressing Send, and can be pinned to a
model. The Antigravity window must be open. Read the README's risk section before using it.

  python -I agy_task.py status
  python -I agy_task.py models
  python -I agy_task.py new  --prompt-file F [--model gemini-4-neon-high] [--title T] [--wait 900] [--force]
  python -I agy_task.py send CONVERSATION_ID --prompt-file F [--wait 900] [--no-echo]
  python -I agy_task.py read CONVERSATION_ID [--all]

Every command prints JSON. The app's local access token is passed only through the child process's
environment and is never printed.

Environment: ANTIGRAVITY_LS_EXE (path to language_server.exe, if it is not found by itself).
"""
import argparse, glob, json, os, re, subprocess, sys, time

__version__ = '0.1.2'

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

AG = os.path.join(os.path.expanduser('~'), '.gemini', 'antigravity')
BRAIN = os.path.join(AG, 'brain')
DEFAULT_EXE = os.path.expandvars(r'%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe')
DEFAULT_MODEL = 'gemini-4-neon-high'
# agentapi honours --model only for a full slug of a model that is in the app's own model menu. Anything
# else is dropped without an error and the app's fallback model (Hydrogen) runs instead. That includes short
# names ("neon", "flash"), the aliases flash/pro/flash_lite that agentapi's help lists, internal
# MODEL_PLACEHOLDER_* ids, and slugs of models that have left the menu.
# Menu slugs seen with language server 2.39 (2026-12). Gemini 3.8 Flash and Gemini 4 Argon were in the
# menu with 2.34 but are gone in 2.39; asking for them now runs Hydrogen. Menus can differ between plans.
KNOWN_MODELS = ['gemini-4-neon-xhigh', 'gemini-4-neon-high', 'gemini-4-neon-medium', 'gemini-4-neon-low',
                'gemini-4-carbon-high', 'gemini-4-carbon-medium', 'gemini-4-carbon-low',
                'gemini-4-hydrogen-tiered-high', 'gemini-4-hydrogen-tiered-xhigh']
REMOVED_MODELS = ['gemini-3.8-flash-high', 'gemini-3.5-flash-lite', 'gemini-4-argon-high']
FULL_SLUG = re.compile(r'gemini-\d+(\.\d+)?-[a-z]+(-[a-z]+)*')
QUIET_SECONDS = 6   # the transcript must be unchanged this long before an answer counts as final
POLL_SECONDS = 3
SAFE_ID = re.compile(r'[0-9A-Za-z-]{8,64}')
# Follow-ups reach the agent as SYSTEM_MESSAGEs, and the Antigravity window does not show them as the user's
# message, so the user sees only the replies. `agentapi send-message --as-user` would fix that but is refused
# from outside ("--as-user can only be used by a sidecar, such as a scheduled automation"; language server
# 2.40.0, 2026-12). So `send` asks the agent to open its reply by quoting the follow-up word for word.
# When the language server version changes, `status` says to re-test --as-user once.
FOLLOWUPS_CHECKED_ON = '2.40.0'
ECHO_HEADING = 'Follow-up instruction (relayed):'
ECHO_HEADER = ('[Relayed follow-up. Before doing anything else, start your reply with the heading "%s" followed '
               'by the full text between the BEGIN and END markers below, copied word for word as a Markdown block '
               'quote. Then carry it out as usual.]\n----- BEGIN FOLLOW-UP -----\n' % ECHO_HEADING)
ECHO_FOOTER = '\n----- END FOLLOW-UP -----'


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def die(msg):
    out({'error': msg})
    sys.exit(1)


def pid_alive(pid):
    try:
        r = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'], capture_output=True, text=True, timeout=15)
        return str(pid) in r.stdout
    except Exception:
        return False


def hub():
    """The newest daemon record of a running Antigravity: {pid, httpPort, csrfToken, lsVersion, ...} or None."""
    hubs = sorted(glob.glob(os.path.join(AG, 'daemon', 'hub_*.json')), key=os.path.getmtime, reverse=True)
    for p in hubs:
        try:
            with open(p, encoding='utf-8') as f:
                h = json.load(f)
        except Exception:
            continue
        if h.get('pid') and h.get('httpPort') and h.get('csrfToken') and pid_alive(int(h['pid'])):
            return h
    return None


def find_exe(h=None):
    """language_server.exe: ANTIGRAVITY_LS_EXE, else the running language server's own path, else the
    default per-user install folder. Returns None if none exists."""
    env = os.environ.get('ANTIGRAVITY_LS_EXE')
    if env:
        return env if os.path.exists(env) else None
    if h and h.get('pid'):
        try:
            path = subprocess.run(['powershell', '-NoProfile', '-Command',
                                   '(Get-Process -Id %d -ErrorAction SilentlyContinue).Path' % int(h['pid'])],
                                  capture_output=True, text=True, timeout=20).stdout.strip()
            if path.lower().endswith('language_server.exe') and os.path.exists(path):
                return path
        except Exception:
            pass
    return DEFAULT_EXE if os.path.exists(DEFAULT_EXE) else None


def ls_cmd(h):
    """The command prefix that starts the language server's CLI (a list, so tests can substitute a fake)."""
    exe = find_exe(h)
    if not exe:
        die('language_server.exe not found. Is the Antigravity desktop app installed? '
            'Set ANTIGRAVITY_LS_EXE to its full path if it is installed somewhere unusual.')
    return [exe]


def agentapi(*args):
    h = hub()
    if not h:
        die('Antigravity is not running (no live daemon record). Open the Antigravity window, then retry.')
    env = dict(os.environ, ANTIGRAVITY_LS_ADDRESS='127.0.0.1:%d' % int(h['httpPort']),
               ANTIGRAVITY_CSRF_TOKEN=h['csrfToken'])
    try:
        r = subprocess.run(ls_cmd(h) + ['agentapi'] + list(args), env=env, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        die('agentapi did not respond within 180 s')
    text = (r.stdout or r.stderr).decode('utf-8', errors='replace')
    try:
        return json.loads(text)
    except Exception:
        die('agentapi returned something that is not JSON: %s' % text.replace(h['csrfToken'], '***')[:500])


def check_id(cid):
    if not SAFE_ID.fullmatch(cid or ''):
        die('not a conversation id: %r' % cid)
    return cid


def transcript_path(cid):
    return os.path.join(BRAIN, cid, '.system_generated', 'logs', 'transcript.jsonl')


def steps(cid):
    p = transcript_path(cid)
    if not os.path.exists(p):
        return []
    res = []
    with open(p, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if isinstance(d, dict):
                res.append(d)
    return res


def is_turn_start(s):
    # A first message, and messages typed in the app, arrive as USER_INPUT. agentapi send-message arrives
    # as a SYSTEM_MESSAGE ("not actually sent by the user") that contains "[Message] ... content=".
    if s.get('type') == 'USER_INPUT':
        return True
    return s.get('type') == 'SYSTEM_MESSAGE' and '[Message]' in (s.get('content') or '')


def turns(st):
    """Split a transcript into turns: each request and the last plain PLANNER_RESPONSE after it."""
    result, cur = [], None
    for s in st:
        if is_turn_start(s):
            cur = {'request': s.get('content', ''), 'answer': None, 'model': None}
            result.append(cur)
        elif s.get('type') == 'PLANNER_RESPONSE' and cur is not None:
            cur['model'] = s.get('model') or cur['model']
            if s.get('content') and not s.get('tool_calls'):
                cur['answer'] = s['content']
            elif s.get('tool_calls'):
                cur['answer'] = None  # still working after this message
    return result


def wait_answer(cid, n_turns_before, wait):
    """Wait until a new turn has a final answer and the transcript has been quiet for a few seconds."""
    p = transcript_path(cid)
    deadline = time.time() + wait
    while time.time() < deadline:
        t = turns(steps(cid))
        if len(t) > n_turns_before and t[-1]['answer'] and time.time() - os.path.getmtime(p) >= QUIET_SECONDS:
            return t[-1]
        time.sleep(POLL_SECONDS)
    t = turns(steps(cid))
    return t[-1] if len(t) > n_turns_before else None


def read_prompt(a):
    if a.prompt_file:
        with open(a.prompt_file, encoding='utf-8-sig') as f:
            text = f.read().strip()
    elif a.prompt:
        text = a.prompt.strip()
    else:
        die('give --prompt-file FILE or --prompt TEXT')
    if not text:
        die('the prompt is empty')
    return text


def strip_request(text):
    m = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', text or '', re.S)
    if m:
        return m.group(1)
    m = re.search(r'content=(.*?)\s*</SYSTEM_MESSAGE>', text or '', re.S)
    return ('[follow-up via agentapi] ' + m.group(1)) if m else text


def report(cid, turn, requested):
    res = {'conversation_id': cid, 'requested_model': requested}
    if not turn:
        res['status'] = 'no answer yet; it may still be running. Use: read %s' % cid
        return res
    res.update(model=turn['model'], answer=turn['answer'])
    if not turn['answer']:
        res['status'] = 'still working when waiting stopped. Use: read %s' % cid
    if requested and turn['model'] and turn['model'] != requested:
        res['warning'] = ('ran on %s, not the requested %s: agentapi only honours models that are in the '
                          "app's model menu. Open the menu in the app to see which ones are there now"
                          % (turn['model'], requested))
    return res


# ---------- commands ----------
def cmd_status(a):
    h = hub()
    exe = find_exe(h)
    res = {'script_version': __version__, 'antigravity_running': bool(h), 'language_server': exe,
           'language_server_version': h and h.get('lsVersion'), 'http_port': h and h.get('httpPort'),
           'transcripts_folder': BRAIN if os.path.isdir(BRAIN) else None}
    problems = []
    if not exe:
        problems.append('language_server.exe not found: install Antigravity, or set ANTIGRAVITY_LS_EXE')
    if not h:
        problems.append('Antigravity is not running: open its window')
    res['ok'], res['problems'] = not problems, problems
    v = h and h.get('lsVersion')
    if v and v != FOLLOWUPS_CHECKED_ON:
        res['note'] = ('language server %s differs from %s, where follow-ups were last checked. Re-test once '
                       'whether `agentapi send-message --as-user` now works (then --no-echo is enough) and '
                       'whether the model menu changed.' % (v, FOLLOWUPS_CHECKED_ON))
    out(res)


def cmd_models(a):
    seen = {}
    for p in glob.glob(os.path.join(BRAIN, '*', '.system_generated', 'logs', 'transcript.jsonl')):
        cid = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))
        for s in steps(cid):
            m = s.get('model')
            if m:
                seen[m] = seen.get(m, 0) + 1
    out({'default': DEFAULT_MODEL, 'known_slugs': KNOWN_MODELS, 'removed_from_menu': REMOVED_MODELS,
         'actually_used_on_this_pc': seen,
         'note': "Pass a full slug of a model in the app's menu; others silently run the fallback model. "
                 'A menu name such as "Gemini 4 Neon (High)" is gemini-4-neon-high. To find the slug of a '
                 'new model, pick it in the app, send any message, then run models again.'})


def cmd_new(a):
    prompt = read_prompt(a)
    if a.model and not a.force:
        if not FULL_SLUG.fullmatch(a.model):
            die('%r is not a full model slug; agentapi would ignore it and run the fallback model. Use one '
                'such as %s (see `models`), or pass --force to send it anyway.' % (a.model, DEFAULT_MODEL))
        if a.model in REMOVED_MODELS:
            die("%s is no longer in Antigravity's model menu (removed by 2.39), so the fallback model would "
                'run instead. Pick another (see `models`), or pass --force if your menu still has it.' % a.model)
    args = ['new-conversation']
    if a.model:
        args.append('--model=' + a.model)
    if a.title:
        args.append('--title=' + a.title)
    r = agentapi(*(args + [prompt]))
    cid = ((r.get('response') or {}).get('newConversation') or {}).get('conversationId')
    if not cid:
        die('could not start a conversation: %s' % json.dumps(r, ensure_ascii=False)[:500])
    out(report(cid, wait_answer(cid, 0, a.wait), a.model))


def cmd_send(a):
    cid = check_id(a.conversation_id)
    prompt = read_prompt(a)
    message = prompt if a.no_echo else ECHO_HEADER + prompt + ECHO_FOOTER
    before = len(turns(steps(cid)))
    r = agentapi('send-message', cid, message)
    if r.get('error'):
        die('send failed: %s' % json.dumps(r, ensure_ascii=False)[:500])
    res = report(cid, wait_answer(cid, before, a.wait), None)
    if not a.no_echo and res.get('answer'):
        flat = ' '.join(res['answer'].split())
        if ECHO_HEADING not in flat or ' '.join(prompt.split())[:30] not in flat:
            res['echo_warning'] = ('the reply does not quote the follow-up, so the user cannot see in the '
                                   'Antigravity window what was asked; tell them')
    out(res)


def cmd_read(a):
    cid = check_id(a.conversation_id)
    t = turns(steps(cid))
    if not t:
        die('no transcript for %s' % cid)
    if a.all:
        out([{'request': strip_request(x['request']), 'model': x['model'], 'answer': x['answer']} for x in t])
    else:
        out({'conversation_id': cid, 'turns': len(t), 'model': t[-1]['model'], 'answer': t[-1]['answer']})


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=__version__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status').set_defaults(f=cmd_status)
    sub.add_parser('models').set_defaults(f=cmd_models)
    n = sub.add_parser('new'); n.set_defaults(f=cmd_new)
    s = sub.add_parser('send'); s.set_defaults(f=cmd_send); s.add_argument('conversation_id')
    for p in (n, s):
        p.add_argument('--prompt-file'); p.add_argument('--prompt')
        p.add_argument('--wait', type=float, default=900, help='seconds to wait for the answer')
    n.add_argument('--model', default=DEFAULT_MODEL, help='full model slug (default: %(default)s)')
    n.add_argument('--title', help='conversation title shown in the app')
    n.add_argument('--force', action='store_true',
                   help='send --model even if it is not a full slug or was removed from the menu')
    s.add_argument('--no-echo', action='store_true',
                   help="don't ask the agent to quote the follow-up at the start of its reply")
    r = sub.add_parser('read'); r.set_defaults(f=cmd_read); r.add_argument('conversation_id')
    r.add_argument('--all', action='store_true')
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    a.f(a)


if __name__ == '__main__':
    main()
