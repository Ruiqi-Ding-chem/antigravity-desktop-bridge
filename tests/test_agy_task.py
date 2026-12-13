"""Tests for agy_task.py. They use a temporary folder with made-up transcripts and a fake language server,
so they need neither Antigravity nor a network connection, and never touch the real ~/.gemini."""
import contextlib, importlib.util, io, json, os, shutil, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, '..', 'skills', 'antigravity-bridge', 'scripts', 'agy_task.py')
FAKE = os.path.join(HERE, 'fake_language_server.py')
TOKEN = 'SECRET-TOKEN-123'

spec = importlib.util.spec_from_file_location('agy_task', SCRIPT)
agy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agy)


def write_jsonl(path, items):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        for it in items:
            f.write((it if isinstance(it, str) else json.dumps(it, ensure_ascii=False)) + '\n')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='agy_bridge_test_')
        self.ag = os.path.join(self.tmp, 'antigravity')
        self.brain = os.path.join(self.ag, 'brain')
        os.makedirs(self.brain)
        self._saved = {k: getattr(agy, k) for k in ('AG', 'BRAIN', 'hub', 'ls_cmd', 'pid_alive',
                                                     'QUIET_SECONDS', 'POLL_SECONDS')}
        agy.AG, agy.BRAIN = self.ag, self.brain
        self._saved_find_exe = agy.find_exe
        agy.hub = lambda: {'pid': 4242, 'httpPort': 51234, 'csrfToken': TOKEN, 'lsVersion': '2.34.0'}
        agy.ls_cmd = lambda h: [sys.executable, FAKE]
        agy.QUIET_SECONDS, agy.POLL_SECONDS = 0, 0.01
        os.environ['FAKE_BRAIN'] = self.brain
        os.environ.pop('FAKE_MODE', None)

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(agy, k, v)
        os.environ.pop('FAKE_BRAIN', None)
        os.environ.pop('FAKE_MODE', None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, *argv):
        """Run a command; return its stdout parsed as JSON (also for errors, which exit with code 1)."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                agy.main(list(argv))
            except SystemExit as e:
                if e.code not in (0, 1, None):
                    raise
        self.last_stdout = buf.getvalue()
        return json.loads(self.last_stdout)

    def last_call(self):
        with open(os.path.join(self.ag, 'fake_call.json'), encoding='utf-8') as f:
            return json.load(f)


class TestTranscripts(Base):
    def test_turns(self):
        st = [
            {'type': 'USER_INPUT', 'content': '<USER_REQUEST>Q1</USER_REQUEST>'},
            {'type': 'PLANNER_RESPONSE', 'model': 'm1', 'content': 'thinking', 'tool_calls': [{}]},
            {'type': 'PLANNER_RESPONSE', 'model': 'm1', 'content': 'A1'},
            {'type': 'SYSTEM_MESSAGE', 'content': 'background note, not a request'},
            {'type': 'SYSTEM_MESSAGE', 'content': '[Message] sender=system content=Q2 </SYSTEM_MESSAGE>'},
            {'type': 'PLANNER_RESPONSE', 'model': 'm1', 'content': 'A2 draft'},
            {'type': 'PLANNER_RESPONSE', 'model': 'm1', 'content': 'checking again', 'tool_calls': [{}]},
        ]
        t = agy.turns(st)
        self.assertEqual(len(t), 2)
        self.assertEqual((t[0]['answer'], t[0]['model']), ('A1', 'm1'))
        self.assertIsNone(t[1]['answer'])  # a tool call after the draft means it is still working

    def test_strip_request(self):
        self.assertEqual(agy.strip_request('x <USER_REQUEST>\n hi \n</USER_REQUEST> y'), 'hi')
        self.assertEqual(agy.strip_request('[Message] content=more please </SYSTEM_MESSAGE>'),
                         '[follow-up via agentapi] more please')
        self.assertEqual(agy.strip_request('plain'), 'plain')

    def test_bad_lines_are_skipped(self):
        p = agy.transcript_path('conv-0001')
        write_jsonl(p, ['not json', '[1]', {'type': 'USER_INPUT', 'content': 'q'},
                        {'type': 'PLANNER_RESPONSE', 'model': 'm', 'content': 'a'}])
        self.assertEqual(self.call('read', 'conv-0001')['answer'], 'a')

    def test_read_all(self):
        p = agy.transcript_path('conv-0002')
        write_jsonl(p, [{'type': 'USER_INPUT', 'content': '<USER_REQUEST>first</USER_REQUEST>'},
                        {'type': 'PLANNER_RESPONSE', 'model': 'm', 'content': 'one'},
                        {'type': 'SYSTEM_MESSAGE', 'content': '[Message] content=second </SYSTEM_MESSAGE>'},
                        {'type': 'PLANNER_RESPONSE', 'model': 'm', 'content': '二'}])
        res = self.call('read', 'conv-0002', '--all')
        self.assertEqual([x['request'] for x in res], ['first', '[follow-up via agentapi] second'])
        self.assertEqual([x['answer'] for x in res], ['one', '二'])

    def test_ids_are_checked(self):
        self.assertIn('not a conversation id', self.call('read', '..\\..\\x')['error'])
        self.assertIn('no transcript', self.call('read', 'conv-9999')['error'])


class TestConversations(Base):
    def test_new(self):
        res = self.call('new', '--prompt', '只读。17 × 23 等于多少？', '--model', 'gemini-4-carbon-high',
                        '--title', 'Arithmetic check')
        self.assertEqual(res['model'], 'gemini-4-carbon-high')
        self.assertEqual(res['answer'], 'answer: 只读。17 × 23 等于多少？')
        self.assertNotIn('warning', res)
        call = self.last_call()
        self.assertEqual(call['args'][:4], ['agentapi', 'new-conversation', '--model=gemini-4-carbon-high',
                                            '--title=Arithmetic check'])
        self.assertEqual((call['address'], call['token']), ('127.0.0.1:51234', TOKEN))
        self.assertNotIn(TOKEN, self.last_stdout)

    def test_default_model(self):
        self.assertEqual(self.call('new', '--prompt', 'hi')['model'], agy.DEFAULT_MODEL)

    def test_short_name_refused(self):
        for name in ('neon', 'flash', 'MODEL_PLACEHOLDER_M318'):
            self.assertIn('not a full model slug', self.call('new', '--prompt', 'hi', '--model', name)['error'])

    def test_removed_model_refused(self):
        self.assertIn('no longer in', self.call('new', '--prompt', 'hi', '--model', 'gemini-3.8-flash-high')['error'])

    def test_force_sends_anyway_and_warns(self):
        res = self.call('new', '--prompt', 'hi', '--model', 'neon', '--force')
        self.assertEqual(res['model'], 'gemini-4-hydrogen-tiered-high')
        self.assertIn('model menu', res['warning'])

    def test_unknown_full_slug_warns(self):
        res = self.call('new', '--prompt', 'hi', '--model', 'gemini-9-imaginary-high')
        self.assertEqual(res['model'], 'gemini-4-hydrogen-tiered-high')
        self.assertIn('warning', res)

    def test_send(self):
        cid = self.call('new', '--prompt', 'first', '--model', 'gemini-4-neon-high')['conversation_id']
        res = self.call('send', cid, '--prompt', 'shorter please')
        self.assertEqual(res['answer'], 'answer: Follow-up instruction (relayed):\n> shorter please\n\ndone')
        self.assertNotIn('echo_warning', res)
        self.assertEqual(res['model'], 'gemini-4-neon-high')
        self.assertEqual(self.call('read', cid)['turns'], 2)
        sent = self.last_call()['args'][-1]
        self.assertIn('BEGIN FOLLOW-UP', sent)
        self.assertIn('shorter please', sent)

    def test_send_no_echo(self):
        cid = self.call('new', '--prompt', 'first')['conversation_id']
        res = self.call('send', cid, '--prompt', 'shorter please', '--no-echo')
        self.assertEqual(res['answer'], 'answer: shorter please')
        self.assertEqual(self.last_call()['args'][-1], 'shorter please')
        self.assertNotIn('echo_warning', res)

    def test_send_echo_missing_warns(self):
        cid = self.call('new', '--prompt', 'first')['conversation_id']
        os.environ['FAKE_MODE'] = 'noecho'
        res = self.call('send', cid, '--prompt', 'shorter please')
        self.assertIn('echo_warning', res)

    def test_no_answer_before_wait_ends(self):
        os.environ['FAKE_MODE'] = 'noanswer'
        res = self.call('new', '--prompt', 'hi', '--wait', '0.05')
        self.assertIn('read', res['status'])
        self.assertIsNone(res['answer'])

    def test_non_json_output_hides_token(self):
        os.environ['FAKE_MODE'] = 'garbage'
        res = self.call('new', '--prompt', 'hi')
        self.assertIn('not JSON', res['error'])
        self.assertNotIn(TOKEN, self.last_stdout)

    def test_empty_prompt(self):
        self.assertIn('empty', self.call('new', '--prompt', '   ')['error'])

    def test_not_running(self):
        agy.hub = lambda: None
        self.assertIn('not running', self.call('new', '--prompt', 'hi')['error'])


class TestSetup(Base):
    def test_hub_picks_newest_live_record(self):
        agy.hub = self._saved['hub']
        daemon = os.path.join(self.ag, 'daemon')
        os.makedirs(daemon)
        records = [('hub_1.json', {'pid': 1, 'httpPort': 1, 'csrfToken': 'a'}, 100),     # alive, oldest
                   ('hub_2.json', {'pid': 2, 'httpPort': 2, 'csrfToken': 'b'}, 200),     # alive
                   ('hub_3.json', {'pid': 3, 'httpPort': 3, 'csrfToken': 'c'}, 300),     # dead
                   ('hub_4.json', 'not json', 400)]
        for name, body, mtime in records:
            p = os.path.join(daemon, name)
            with open(p, 'w', encoding='utf-8') as f:
                f.write(body if isinstance(body, str) else json.dumps(body))
            os.utime(p, (mtime, mtime))
        agy.pid_alive = lambda pid: pid in (1, 2)
        self.assertEqual(agy.hub()['httpPort'], 2)
        agy.pid_alive = lambda pid: False
        self.assertIsNone(agy.hub())

    def test_status_when_closed(self):
        agy.hub = lambda: None
        res = self.call('status')
        self.assertFalse(res['ok'])
        self.assertFalse(res['antigravity_running'])
        self.assertTrue(any('not running' in p for p in res['problems']))

    def test_status_notes_new_language_server(self):
        agy.find_exe = lambda h=None: 'C:/fake/language_server.exe'
        try:
            agy.hub = lambda: {'pid': 1, 'httpPort': 2, 'csrfToken': TOKEN, 'lsVersion': agy.FOLLOWUPS_CHECKED_ON}
            self.assertNotIn('note', self.call('status'))
            agy.hub = lambda: {'pid': 1, 'httpPort': 2, 'csrfToken': TOKEN, 'lsVersion': '9.9.9'}
            res = self.call('status')
            self.assertIn('--as-user', res['note'])
            self.assertNotIn(TOKEN, self.last_stdout)
        finally:
            agy.find_exe = self._saved_find_exe

    def test_models(self):
        write_jsonl(agy.transcript_path('conv-0003'), [
            {'type': 'USER_INPUT', 'content': 'q'},
            {'type': 'PLANNER_RESPONSE', 'model': 'gemini-4-neon-high', 'content': 'a'},
            {'type': 'PLANNER_RESPONSE', 'model': 'gemini-4-neon-high', 'content': 'b'}])
        res = self.call('models')
        self.assertEqual(res['actually_used_on_this_pc'], {'gemini-4-neon-high': 2})
        self.assertEqual(res['default'], 'gemini-4-neon-high')

    def test_exe_from_environment(self):
        exe = os.path.join(self.tmp, 'language_server.exe')
        open(exe, 'w').close()
        os.environ['ANTIGRAVITY_LS_EXE'] = exe
        try:
            self.assertEqual(agy.find_exe(), exe)
            os.environ['ANTIGRAVITY_LS_EXE'] = os.path.join(self.tmp, 'missing.exe')
            self.assertIsNone(agy.find_exe())
        finally:
            os.environ.pop('ANTIGRAVITY_LS_EXE', None)


if __name__ == '__main__':
    unittest.main()
