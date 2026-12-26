"""Render realistic Antigravity snapshots in an isolated cache directory."""
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
agy = runpy.run_path(str(ROOT / 'agy' / 'agy_status.py'))
NOW = datetime(2026, 10, 10, 13, 5).timestamp()
EXAMPLE = dict(
    model=dict(id='gemini-neon-xhigh', display_name='Gemini Neon (XHigh)', effort='xhigh'),
    agent_state='working', conversation_id='fixture-987', plan_tier='Pro', terminal_width=225,
    workspace=dict(current_dir='/work/night'), conversation_title='Moonlight',
    context_window=dict(total_input_tokens=42000, total_output_tokens=2000,
                        used_percentage=32, context_window_size=1048576,
                        current_usage=dict(input_tokens=100, cache_read_input_tokens=900)),
    quota={'gemini-weekly': dict(remaining_fraction=.82, reset_in_seconds=259200),
           '3p-weekly': dict(remaining_fraction=.47, reset_in_seconds=432000),
           'gemini-5h': dict(remaining_fraction=.13, reset_in_seconds=3900)},
    email='do-not-display@example.org', transcript_path='/private/transcript',
    vcs={'branch':'secret-branch'}, subagents=[dict(status='running'),dict(status='completed')],
    task_count=2, artifact_count=3,
)


class AgYTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.root = Path(self.d.name)
        self.event = copy.deepcopy(EXAMPLE)
        self.cfg = dict(agy['preferences'](), name='Mika', plan='', portrait='text', character='house')

    def output(self, at=NOW):
        result = agy['render'](self.event, self.cfg, at, self.root)
        rows = result.splitlines()
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertLessEqual(agy['width'](row), self.event.get('terminal_width', 120))
        return agy['SGR'].sub('', result)

    def test_current_plan_and_dual_quotas(self):
        text = self.output()
        for part in ('Mika · Pro', 'Gemini Neon xhigh', '翡翠', '32% / 1M', '周剩余',
                     '5h剩余', '13%', '82%', '1h05m重置', '42K', '2K', '总计 44K', '助手完成 1/2', '本次缓存占比 90.0%'):
            self.assertIn(part, text)
        for forbidden in ('47%', 'secret-branch', '@', '/private/', 'Pro20x'):
            self.assertNotIn(forbidden, text)
        self.event['model'] = dict(display_name='Claude')
        alternate = self.output()
        self.assertIn('47%', alternate)
        self.assertNotIn('82%', alternate)
        self.assertNotIn('5h剩余', alternate)
        self.assertEqual(len(list(self.root.glob('agy-weekly-*.json'))), 2)

    def test_absent_or_disabled_quota_is_not_zero(self):
        for buckets in ({}, {'gemini-5h':dict(disabled=True, remaining_fraction=.33)},
                        {'3p-weekly':dict(remaining_fraction=.6)},
                        {'gemini-weekly':dict(disabled=True, remaining_fraction=0)}):
            self.event['quota'] = buckets
            self.assertIn('周剩余 —', self.output())
        self.event['quota'] = {'gemini-weekly':dict(remaining_amount=320)}
        self.assertIn('周剩余 320', self.output())
        self.assertNotIn('320%', self.output())

    def test_single_week_or_short_preserves_real_window(self):
        self.event['quota'] = {'gemini-weekly': dict(remaining_fraction=.72,
                                                     reset_in_seconds=259200)}
        row = self.output().splitlines()[1]
        self.assertIn('周剩余 ███████░░░ 72%  3天0小时后重置', row)
        self.assertNotIn('5h剩余', row)
        self.event['quota'] = {'gemini-5h': dict(remaining_fraction=1, reset_in_seconds=300)}
        row = self.output().splitlines()[1]
        self.assertIn('5h剩余 ██████████ 100% 5m重置', row)
        self.assertNotIn('周剩余', row)
        self.event['quota']['gemini-5h'] = dict(remaining_amount=0.5)
        row = self.output().splitlines()[1]
        self.assertIn('5h剩余 0.5', row)
        self.assertNotIn('0.5%', row)

    def test_percentages_survive_narrow_layouts(self):
        for short, week in ((.13, .82), (0, 1), (1, 1), (.003, .995)):
            self.event['quota']['gemini-5h']['remaining_fraction'] = short
            self.event['quota']['gemini-weekly']['remaining_fraction'] = week
            self.event['context_window'].update(used_percentage=100, context_window_size=828400)
            def pct(value):
                if 0 < value < .01:
                    return '<1%'
                if .99 < value < 1:
                    return '>99%'
                return f'{value * 100:.0f}%'
            for columns in (64, 72, 80, 90, 100, 119, 132, 148, 160, 234, 322):
                with self.subTest(columns=columns, short=short, week=week):
                    self.event['terminal_width'] = columns
                    row = self.output().splitlines()[1]
                    self.assertIn('上下文', row)
                    first, second = row.split('5h剩余')[1].split('周剩余')
                    self.assertIn(pct(short), first)
                    self.assertIn(pct(week), second)
                    if columns >= 119:
                        self.assertRegex(row, r'5h剩余 [█░]{10} .*周剩余 [█░]{10} ')
                        self.assertEqual(row.count('重置'), 2)

    def test_independent_resets_and_provider_groups(self):
        stamp = datetime.fromtimestamp(NOW+124*60, timezone.utc).isoformat().replace('+00:00','Z')
        self.event['quota']['3p-5h'] = dict(remaining_fraction=.64, reset_time=stamp,
                                           reset_in_seconds=59)
        for name in ('Claude Sonnet', 'OpenAI GPT', '3p-model', '3P'):
            self.event['model'] = {'display_name':name}
            row = self.output().splitlines()[1]
            self.assertIn('64% 2h04m重置', row)
            self.assertIn('47%', row)
            self.assertNotIn('13%', row)
            self.assertNotIn('82%', row)
        self.event['model'] = {'id':'3p-claude', 'display_name':'Gemini alias'}
        self.assertIn('64%', self.output())
        self.event['model'] = {'id':'gemini-neon'}
        self.event['quota']['gemini-5h']['disabled'] = True
        self.assertNotIn('5h剩余', self.output())
        self.event['quota']['gemini-weekly']['disabled'] = True
        self.assertIn('周剩余 —', self.output())
        self.event['model'] = {}
        self.assertNotIn('64%', self.output())

    def test_invalid_fields_do_not_fabricate_percentages(self):
        for bad in (None, -1, 1.1, True, '0.42', {}, [], float('nan'), float('inf')):
            value = dict(remaining_fraction=bad, reset_in_seconds=1300)
            self.event['quota'] = {'gemini-weekly':value, 'gemini-5h':value}
            row = self.output().splitlines()[1]
            self.assertIn('周剩余 —', row)
            self.assertNotIn('5h剩余', row)
            self.assertNotIn('0%', row)
            self.assertNotIn('重置', row)
        self.event['quota'] = {'gemini-hourly':dict(remaining_fraction=.2),
                               'gemini-5h':dict(remaining_fraction=0, reset_time='bad')}
        row = self.output().splitlines()[1]
        self.assertIn('5h剩余 ░░░░░░░░░░ 0%', row)
        self.assertNotIn('重置', row)

    def test_short_quota_does_not_trigger_weekly_prediction_or_warning(self):
        self.cfg['character'] = 'kohaku'
        self.event['quota'] = {'gemini-5h':dict(remaining_fraction=.02, reset_in_seconds=300)}
        rendered = self.output()
        self.assertIn('5h剩余', rendered)
        self.assertNotIn('周额度', rendered)
        self.assertFalse(list(self.root.glob('agy-weekly-*.json')))
        self.event['quota']['gemini-weekly'] = dict(remaining_fraction=.9, reset_in_seconds=86400)
        self.assertNotIn('周额度见底', self.output())
        points = json.loads((self.root/'agy-weekly-gemini.json').read_bytes())[1]
        self.assertAlmostEqual(points[-1][-1], 10.0)
        self.event['quota']['gemini-weekly']['remaining_fraction'] = .01
        self.assertIn('周额度见底', self.output(NOW+1))

    def test_nulls_and_host_width(self):
        self.event = dict(model=None, agent_state='initializing', context_window=None)
        self.assertIn('Antigravity', self.output())
        self.cfg['width'] = 250
        for width in (16,24,38,54,63,80,97,112,136,148,173,208,276):
            self.event = dict(EXAMPLE, terminal_width=width)
            self.output()
        self.event.update(tool_confirmation_pending=True)
        self.assertIn('等待确认', self.output())

    def test_all_animated_characters(self):
        self.cfg.update(portrait='font', focus=False)
        for mode in (*agy['POSES'], 'hisui','blush','akiha','soft'):
            self.cfg['character'] = mode
            frames = set()
            for s in range(16):
                rows = self.output(NOW+s).splitlines()
                tiles = ''.join(r[:13] for r in rows)
                self.assertEqual(list(map(ord, tiles)),list(range(ord(tiles[0]),ord(tiles[0])+39)))
                frames.add(tiles)
            self.assertEqual(len(frames),6,mode)
        self.cfg.update(portrait='text')
        self.assertNotRegex(self.output(), r'[\ue000-\uf8ff]')

    def test_terminal_escapes_and_storage(self):
        self.event['conversation_title'] = 'alarm\n\033]2;title\007'
        self.event['model'] = {'display_name': 'bad\r\033[0m\u202e'}
        self.assertNotRegex(self.output(), r'[\x00-\x09\x0b-\x1f\x7f\u202e]')
        for p in self.root.glob('*.json'):
            text = p.read_text('utf8')
            for part in ('fixture-987', 'title', '@example', 'night', 'transcript', 'Mika'):
                self.assertNotIn(part,text)

    def test_installed_command_receives_stdin(self):
        home = self.root/'test agy'
        subprocess.run([sys.executable,'-I','-B','-X','utf8',str(ROOT/'install_agy.py'),
                        '--agy-home',str(home),'--character','blush','--name','Alice'],
                       check=True, capture_output=True,timeout=15)
        cmd = json.loads((home/'settings.json').read_bytes())['statusLine']['command']
        proc = subprocess.run(cmd, shell=True, input=json.dumps(EXAMPLE).encode(),
                              capture_output=True, cwd=self.root, timeout=5, check=True)
        self.assertEqual(len(proc.stdout.splitlines()),3)
        self.assertIn('Alice少爷',proc.stdout.decode())
        self.assertNotIn('example.org',proc.stdout.decode())


if __name__ == '__main__':
    unittest.main()
