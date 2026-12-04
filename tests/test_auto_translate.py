import unittest
from unittest import mock
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from scripts import auto_translate

class TestAutoTranslate(unittest.TestCase):
    def test_cache_load_and_save(self):
        cache = {'test': 'val'}
        tmp = Path('.test_translation_cache.json')
        auto_translate.CACHE_FILE = tmp
        auto_translate.save_cache(cache)
        loaded = auto_translate.load_cache()
        self.assertEqual(loaded, cache)
        tmp.unlink()

    def test_ck_hash(self):
        ck = auto_translate.CACHE_FILE.parent / 'test_ck.txt'
        text = 'Hello world'
        h = auto_translate.hashlib.sha256(text.encode()).hexdigest()[:16]
        self.assertEqual(len(h), 16)


class TestSyncList(unittest.TestCase):
    """sync_list keeps French by the recorded hash of its English, not by the cache."""
    key = staticmethod(auto_translate.cache_key)

    def run_sync(self, en, fr, src, **kw):
        cache = {}
        with mock.patch.object(auto_translate, 'translate_text',
                               side_effect=lambda text, cache, force, feminine=False: 'MT:' + text) as tr:
            new_fr, new_src = auto_translate.sync_list('t', en, fr, src, cache, **kw)
        return new_fr, new_src, cache, tr

    def test_keeps_hand_french_without_cache(self):
        new_fr, new_src, cache, tr = self.run_sync(['A', 'B'], ['a', 'b'], [self.key('A'), self.key('B')])
        self.assertEqual(new_fr, ['a', 'b'])
        tr.assert_not_called()
        self.assertEqual(cache, {self.key('A'): 'a', self.key('B'): 'b'})   # memo refilled

    def test_translates_only_changed_english(self):
        new_fr, new_src, _, tr = self.run_sync(['A', 'B2'], ['a', 'b'], [self.key('A'), self.key('B')])
        self.assertEqual(new_fr, ['a', 'MT:B2'])
        self.assertEqual(new_src, [self.key('A'), self.key('B2')])
        self.assertEqual(tr.call_count, 1)

    def test_translates_new_entry(self):
        new_fr, _, _, tr = self.run_sync(['A', 'C'], ['a'], [self.key('A')])
        self.assertEqual(new_fr, ['a', 'MT:C'])

    def test_accept_records_current_english(self):
        new_fr, new_src, _, tr = self.run_sync(['A2'], ['a (hand)'], [self.key('A')], accept=True)
        self.assertEqual(new_fr, ['a (hand)'])
        self.assertEqual(new_src, [self.key('A2')])
        tr.assert_not_called()

    def test_force_retranslates(self):
        new_fr, _, _, _ = self.run_sync(['A'], ['a'], [self.key('A')], force=True)
        self.assertEqual(new_fr, ['MT:A'])


if __name__ == '__main__':
    unittest.main()
