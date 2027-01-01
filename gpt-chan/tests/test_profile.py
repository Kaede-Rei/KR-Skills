"""Exercise profile management entirely inside disposable Codex homes."""
import codecs
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shlex
import sys
import tempfile
import unicodedata
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import install_profile as profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='profile ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / '个人 home'
        self.file = self.home / 'AGENTS.md'
        self.skill = self.home / 'skills/gpt-chan'
        self.python = self.home / 'my venv/python'

    def configure(self, action='install', **options):
        return profile.configure(self.home, self.skill, self.python, action, **options)

    def backups(self):
        return list(self.home.glob('AGENTS.md.*.bak'))

    def test_compact_profile_routes_to_all_memory_modes(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / "memory/CONSOLIDATION.md").read_text("utf8")
        memory = profile.section(self.skill, self.python).split("### 私人记忆")[1]
        self.assertLess(len(memory.split("```")[0]), 1350)
        for term in ("转述", "对外写作", "子代理", "不读聊天历史文件", "等待恢复",
                     "attend", "--offline time", "--offline preflight", "不补原文",
                     "重要更正", "episode --turn", "episode --batch", "原窗口", "手记",
                     "journal", "forget", "dialogue", "中断重读", "反例", "英语", "独立使用"):
            self.assertIn(term, memory)
        for term in ("review_moments", "两个独立片刻", "同一编号", "不复制或保留旧正文",
                     "## 双方暂存与次晨提炼", "## 按需选记与回看", "## 英语学习", "### SQLite 分页回看"):
            self.assertIn(term, guide)

    def test_direct_reply_rules_and_examples(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / 'references/interaction/conversation.md').read_text('utf8')
        persona = (root / 'references/identity/persona.md').read_text('utf8')
        block = profile.section(self.skill, self.python)
        rule = '全文禁止使用中文句号，每段末尾禁止使用任何标点'
        for content in (block, guide, (root / 'SKILL.md').read_text('utf8')):
            self.assertIn(rule, content)
        self.assertNotIn('\u3002', block)
        self.assertNotIn('\u3002', guide)

        # Check authored reply examples, not Markdown delimiters or code samples.
        def valid(line):
            visible = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', line).replace('**', '').strip()
            return bool(visible) and '\u3002' not in visible and not unicodedata.category(visible[-1]).startswith('P')

        example = '这些属于稳定的交流规则，应该跟着我跨设备走'
        self.assertTrue(valid(example))
        self.assertFalse(valid(example.replace('，', '\u3002')))
        for end in ('\u3002', '，', '！', '?', '.', '……', '）', '」'):
            self.assertFalse(valid(f'**{example}{end}**'))
        self.assertFalse(valid('[查看说明！](docs.md)'))
        lines = [line[2:] for line in guide.splitlines() if line.startswith('> ')]
        self.assertTrue(lines)
        samples = persona.split('| 情境 | 台词与动作 |', 1)[1].split('\n\n', 1)[0]
        dialogue = [line.split('|')[2].strip() for line in samples.splitlines() if line.startswith('| ')]
        self.assertTrue(dialogue)
        for line in lines + dialogue:
            self.assertTrue(valid(line), line)

    def test_bilingual_guidance_survives_profile_upgrade(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / 'references/interaction/conversation.md').read_text('utf8')
        skill = (root / 'SKILL.md').read_text('utf8')
        self.home.mkdir()
        previous = ('before\n' + profile.BEGIN + '\nold policy\n' + profile.END + '\nafter\n').encode()
        self.file.write_bytes(previous)
        self.assertTrue(self.configure())
        edited = self.file.read_text('utf8')
        self.assertTrue(edited.startswith('before\n'))
        self.assertTrue(edited.endswith('after\n'))
        self.assertNotIn('old policy', edited)
        self.assertEqual(self.backups()[0].read_bytes(), previous)
        self.assertFalse(self.configure())
        for text in (edited, guide, skill):
            self.assertIn('30–40%', text)
            self.assertIn('完整英文句子', text)
            self.assertIn('允许半句', text)
        for rule in ('不默认逐句翻译', '不要求重说', '不自动开启练习', '可全中文', '默认纯中文'):
            self.assertIn(rule, edited)
        for anchor in ('标点与语言', '英语交流与纠错'):
            self.assertIn('## ' + anchor, guide)
            self.assertIn('conversation.md#' + anchor, skill)

    def test_markdown_review_paths_for_both_platforms(self):
        for path, absolute in (
            (PureWindowsPath("D:/资料 (x)#%[1]/AGENTS.md"), "D:/"),
            (PurePosixPath("/资料 (x)#%[1]/AGENTS.md"), "/"),
        ):
            self.assertEqual(profile.review_link(path),
                             f'[AGENTS.md]({absolute}%E8%B5%84%E6%96%99%20%28x%29%23%25%5B1%5D/AGENTS.md)')
        with self.assertRaises(ValueError):
            profile.review_link(Path('AGENTS.md'))

    def test_review_receipt_follows_real_backup_and_uninstall(self):
        self.home.mkdir()
        self.file.write_bytes(b'personal rules')
        older = self.home / 'AGENTS.md.old.bak'
        older.write_bytes(b'older settings')
        logs = []
        self.assertIs(self.configure(dry_run=True, report=logs.append), True)
        self.assertIn('拟更新', logs[-1])
        self.assertNotIn('.bak', logs[-1])
        self.assertEqual(self.backups(), [older])
        self.assertIs(self.configure(report=logs.append), True)
        first, = set(self.backups()) - {older}
        self.assertEqual(first.read_bytes(), b'personal rules')
        self.assertIn(profile.review_link(self.file), logs[-1])
        self.assertIn(profile.review_link(first), logs[-1])
        self.assertNotIn(older.name, logs[-1])
        self.assertIs(self.configure(report=logs.append), False)
        self.assertIn('未更改', logs[-1])
        self.assertNotIn('.bak', logs[-1])
        self.assertIs(self.configure('uninstall', report=logs.append), True)
        last, = set(self.backups()) - {older, first}
        self.assertIn('保留其余规则', logs[-1])
        self.assertIn(profile.review_link(self.file), logs[-1])
        self.assertIn(profile.review_link(last), logs[-1])
        self.assertEqual(self.file.read_bytes(), b'personal rules')
        self.assertIs(self.configure('uninstall', report=logs.append), False)
        self.assertIn('无需卸载', logs[-1])
        self.assertNotIn('.bak', logs[-1])

    def test_clean_home_and_idempotence(self):
        self.assertTrue(self.configure(dry_run=True))
        self.assertFalse(self.configure('uninstall'))
        with self.assertRaises(ValueError):
            self.configure('check')
        self.assertFalse(self.home.exists())
        self.assertTrue(self.configure())
        data = self.file.read_text(encoding='utf8')
        for ref in ['references/identity/persona.md', 'references/interaction/conversation.md',
                    'references/interaction/dispatch.md', 'references/interaction/voice-reply.md',
                    'memory/README.md', 'memory/CONSOLIDATION.md']:
            self.assertIn(str(self.skill / ref), data)
        for rule in ('龙族的骄傲', 'project-management', 'scope_enabled', '--offline recall',
                     '只查开关', '只在本人要求管理记忆时', '审核链接', '--offline morning', 'distill',
                     '--offline cues', 'capture', 'experience', 'episode', '06:00', 'next_page',
                     '当前模型判断语义', '第 1、3、7、14、30 天', '仅整理回执', '不抄原话'):
            self.assertIn(rule, data)
        for private in ('IELTS', 'companion-memory', 'reply04.py'):
            self.assertNotIn(private, data)
        for action in ['on', 'off', 'status']:
            line, = [s for s in data.splitlines() if s.endswith('session ' + action)]
            args = [str(self.python), str(self.skill / 'memory/memory.py')]
            if os.name == 'nt':
                self.assertEqual(line, f"& '{args[0]}' '{args[1]}' session {action}")
            else:
                self.assertEqual(shlex.split(line), [*args, 'session', action])
        before = self.file.stat().st_mtime_ns
        self.assertFalse(self.configure('check'))
        self.assertFalse(self.configure())
        self.assertEqual(before, self.file.stat().st_mtime_ns)
        self.assertEqual(self.backups(), [])
        self.assertTrue(self.configure('uninstall'))
        self.assertFalse(self.file.exists())
        self.assertEqual(len(self.backups()), 1)
        self.assertFalse(self.configure('uninstall'))
        self.assertEqual(len(self.backups()), 1)

    def test_update_preserves_surrounding_bytes_and_backup(self):
        self.home.mkdir()
        tail = '## 旧库\r\n按旧规则读取\r\n设备设置  '.encode()
        original = codecs.BOM_UTF8 + tail
        self.file.write_bytes(original)
        self.configure()
        self.assertEqual(self.backups()[0].read_bytes(), original)
        first = self.file.read_bytes()
        self.assertTrue(first.endswith(tail))
        self.assertTrue(first.startswith(codecs.BOM_UTF8))
        self.assertNotIn(b'\n', first.replace(b'\r\n', b''))
        prefix = codecs.BOM_UTF8 + b'# user header\r\n'
        before = prefix + first[len(codecs.BOM_UTF8):]
        self.file.write_bytes(before)
        self.python = self.home / "new 'venv'/python"
        with self.assertRaises(ValueError):
            self.configure('check')
        self.assertTrue(self.configure(dry_run=True))
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(len(self.backups()), 1)
        self.assertTrue(self.configure())
        after = self.file.read_bytes()
        self.assertNotIn(b'my venv', after)
        self.assertEqual(after.count(profile.BEGIN.encode()), 1)
        self.assertFalse(self.configure('check'))
        self.assertTrue(self.configure('uninstall', dry_run=True))
        self.assertEqual(after, self.file.read_bytes())
        self.configure('uninstall')
        self.assertEqual(self.file.read_bytes(), prefix + tail)
        self.assertCountEqual([p.read_bytes() for p in self.backups()], [original, before, after])

    def test_refuse_malformed_or_duplicate_markers(self):
        self.home.mkdir()
        start, stop = profile.BEGIN, profile.END
        for text in [start, stop, f'{stop}\n{start}', f'{start}\n{stop}\n{start}\n{stop}',
                     f'{start} extra\n{stop}', f'{start}\n{stop[:-1]}']:
            self.file.write_bytes(text.encode())
            for action in ['install', 'check', 'uninstall']:
                with self.subTest(text=text, action=action), self.assertRaises(ValueError):
                    self.configure(action)
            self.assertEqual(self.file.read_bytes(), text.encode())
        self.assertEqual(self.backups(), [])

    def test_override_and_invalid_text(self):
        self.home.mkdir()
        override = self.home / 'AGENTS.override.md'
        override.write_bytes(b'private override')
        with self.assertRaises(ValueError):
            self.configure()
        self.assertFalse(self.file.exists())
        override.write_bytes(b'')
        self.file.write_bytes(b'\xff')
        with self.assertRaises(ValueError):
            self.configure()
        self.assertEqual(self.file.read_bytes(), b'\xff')
        self.assertEqual(self.backups(), [])

    def test_symlink_refused(self):
        self.home.mkdir()
        other = self.home / 'other.md'
        other.write_bytes(b'private')
        try:
            self.file.symlink_to(other)
        except OSError as exc:
            if getattr(exc, 'winerror', None) != 1314:
                raise
            # Unelevated Windows without Developer Mode cannot create symlinks.
            is_link = Path.is_symlink
            with patch.object(Path, 'is_symlink', lambda p: p == self.file or is_link(p)):
                with self.assertRaises(ValueError):
                    self.configure()
            self.assertFalse(self.file.exists())
            self.assertEqual(self.backups(), [])
            return
        with self.assertRaises(ValueError):
            self.configure()
        self.assertTrue(self.file.is_symlink())
        self.assertEqual(other.read_bytes(), b'private')
        self.assertEqual(self.backups(), [])

    def test_atomic_failure_keeps_old_file(self):
        self.home.mkdir()
        self.file.write_bytes(b'keep this')
        logs = []
        with patch.object(profile.os, 'replace', side_effect=OSError('locked')), self.assertRaises(OSError):
            self.configure(report=logs.append)
        self.assertFalse(logs)
        self.assertEqual(self.file.read_bytes(), b'keep this')
        self.assertEqual(list(self.home.iterdir()), [self.file])

    def test_concurrent_edit_prevents_replace(self):
        self.home.mkdir()
        self.file.write_bytes(b'first')
        write = profile.write_local

        def concurrent(home, data, suffix):
            temp = write(home, data, suffix)
            if suffix == '.tmp':
                self.file.write_bytes(b'edited')
            return temp

        with patch.object(profile, 'write_local', concurrent), self.assertRaises(ValueError):
            self.configure()
        self.assertEqual(self.file.read_bytes(), b'edited')
        self.assertEqual(list(self.home.iterdir()), [self.file])


if __name__ == '__main__':
    unittest.main()
