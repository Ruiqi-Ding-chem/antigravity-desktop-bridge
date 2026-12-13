"""A stand-in for `language_server.exe agentapi` used by the tests. It never contacts anything.

new-conversation [--model=M] [--title=T] PROMPT   writes a made-up transcript under FAKE_BRAIN and prints
                                                 the JSON agentapi prints. Unknown slugs fall back to
                                                 Hydrogen, as the real app does.
send-message ID CONTENT                          appends a follow-up turn, recorded the way the app records it.
FAKE_MODE=noanswer: the agent starts working but never finishes. A follow-up that asks for an echo is
answered with the quoted follow-up first, as real agents do; FAKE_MODE=noecho skips the quote. FAKE_MODE=garbage: print non-JSON
that echoes the access token, to check that the caller masks it.
Every call saves its arguments and the two environment variables to FAKE_BRAIN/../fake_call.json.
"""
import json, os, sys, uuid

brain = os.environ['FAKE_BRAIN']
args = sys.argv[1:]
mode = os.environ.get('FAKE_MODE', '')
with open(os.path.join(os.path.dirname(brain), 'fake_call.json'), 'w', encoding='utf-8') as f:
    json.dump({'args': args, 'address': os.environ.get('ANTIGRAVITY_LS_ADDRESS'),
               'token': os.environ.get('ANTIGRAVITY_CSRF_TOKEN')}, f, ensure_ascii=False)
if mode == 'garbage':
    print('panic: bad token %s' % os.environ.get('ANTIGRAVITY_CSRF_TOKEN'))
    sys.exit(2)

AVAILABLE = {'gemini-4-neon-high', 'gemini-4-neon-xhigh', 'gemini-4-neon-low', 'gemini-4-carbon-high'}
assert args[0] == 'agentapi'


def write(cid, steps):
    folder = os.path.join(brain, cid, '.system_generated', 'logs')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'transcript.jsonl'), 'a', encoding='utf-8') as f:
        for s in steps:
            f.write(json.dumps(s, ensure_ascii=False) + '\n')


def answer_steps(model, text):
    steps = [{'type': 'PLANNER_RESPONSE', 'model': model, 'content': 'Let me look.',
              'tool_calls': [{'name': 'run_command'}]},
             {'type': 'GENERIC', 'content': 'tool output'}]
    if mode != 'noanswer':
        steps.append({'type': 'PLANNER_RESPONSE', 'model': model, 'content': 'answer: ' + text})
    return steps


if args[1] == 'new-conversation':
    opts = dict(a[2:].split('=', 1) for a in args[2:-1])
    prompt = args[-1]
    model = opts.get('model') if opts.get('model') in AVAILABLE else 'gemini-4-hydrogen-tiered-high'
    cid = str(uuid.uuid4())
    write(cid, [{'type': 'USER_INPUT', 'content': '<USER_REQUEST>\n%s\n</USER_REQUEST>' % prompt}]
          + answer_steps(model, prompt))
    print(json.dumps({'response': {'newConversation': {'conversationId': cid}}}))
elif args[1] == 'send-message':
    cid, content = args[2], args[3]
    steps = []
    p = os.path.join(brain, cid, '.system_generated', 'logs', 'transcript.jsonl')
    with open(p, encoding='utf-8') as f:
        model = [json.loads(l).get('model') for l in f if '"model"' in l][-1]
    begin, end = '----- BEGIN FOLLOW-UP -----\n', '\n----- END FOLLOW-UP -----'
    reply = content
    if begin in content and mode != 'noecho':
        body = content.split(begin, 1)[1].split(end, 1)[0]
        reply = 'Follow-up instruction (relayed):\n> %s\n\ndone' % body
    elif begin in content:
        reply = 'done'
    write(cid, [{'type': 'SYSTEM_MESSAGE', 'content': '<SYSTEM_MESSAGE>This message is not actually sent by the '
                 'user. [Message] sender=system content=%s </SYSTEM_MESSAGE>' % content}]
          + answer_steps(model, reply))
    print(json.dumps({'response': {}}))
else:
    print(json.dumps({'error': 'unknown command'}))
