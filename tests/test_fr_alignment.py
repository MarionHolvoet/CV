"""The French skills, traits and bullets must translate the English now in the TeX.

FR["fr_src"] records, per list and index, the hash of the English each French entry was
written for. If this test fails, the English changed without its French: run
`python scripts/auto_translate.py` (machine translation of the changed entries), or write
the French by hand and run `python scripts/auto_translate.py --accept`.
"""
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import tex_watch
from scripts.auto_translate import cache_key


class TestFrenchAlignment(unittest.TestCase):
    def test_french_entries_translate_current_english(self):
        data = tex_watch.parse_tex(tex_watch.TEX_FILE)
        fr, src = tex_watch.FR, tex_watch.FR["fr_src"]
        lists = [("skills_fr", data["left"]["skills"], fr["skills_fr"]),
                 ("traits_fr", data["left"]["traits"], fr["traits_fr"])]
        experience = data["right"]["experience"]
        for key, exp in zip(tex_watch.exp_fr_keys(experience), experience):
            lists.append((key, exp["items"], fr["exp_items_fr"].get(key, [])))
        for key, en_items, fr_items in lists:
            with self.subTest(key):
                self.assertEqual(len(fr_items), len(en_items), f"{key}: French and English lengths differ")
                recorded = src.get(key, [])
                stale = [f"#{i}: {en!r}" for i, en in enumerate(en_items)
                         if i >= len(recorded) or recorded[i] != cache_key(en)]
                self.assertEqual(stale, [], f"{key}: English changed without its French")


if __name__ == '__main__':
    unittest.main()
