import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import tex_watch

class TestTexWatch(unittest.TestCase):
    def test_tex_to_html_inline(self):
        tex = r"\textbf{Bold} and \textit{Italic} and \emph{Emph}"  # basic markup
        html = tex_watch.tex_to_html_inline(tex)
        self.assertIn('<b>Bold</b>', html)
        self.assertIn('<i>Italic</i>', html)
        self.assertIn('<i>Emph</i>', html)

    def test_strip_tex(self):
        tex = r"Some \textbf{bold} text"
        plain = tex_watch.strip_tex(tex)
        self.assertIn('bold', plain)
        self.assertNotIn('\\textbf', plain)

    def test_parse_tex(self):
        # Only check that parsing does not throw and returns a dict
        data = tex_watch.parse_tex(tex_watch.TEX_FILE)
        self.assertIsInstance(data, dict)
        self.assertIn('name', data)
        self.assertIn('left', data)
        self.assertIn('right', data)

    def test_strip_tex_dashes(self):
        # the em dash must be replaced before the en dash, or "---" becomes "–-"
        self.assertEqual(tex_watch.strip_tex("a---b -- c"), "a\u2014b \u2013 c")

    def test_parse_sidebar_cert_title_with_nested_braces(self):
        # \textregistered{} inside the title argument must not cut the title short
        left = tex_watch._parse_left(
            "\\lsection{Certifications}\n"
            r"\lcertitem{iSAQB\textregistered{} CPSA-F}{Line one\\Line two}{September 2024}" "\n")
        self.assertEqual(left['certs'], [
            {'title': 'iSAQB\u00ae CPSA-F', 'sub': 'Line one<br/>Line two', 'date': 'September 2024',
             'items': []}])

    def test_parse_certifications(self):
        left = tex_watch._parse_left(
            "\\lsection{Certifications}\n"
            r"\lcertitem{Cert X}{Issuer\\Online course}{May 2030}" "\n")
        self.assertEqual(left['certs'], [
            {'title': 'Cert X', 'sub': 'Issuer<br/>Online course', 'date': 'May 2030', 'items': []}])
        right = tex_watch._parse_right(
            "\\rsection{Certifications}\n"
            r"\certentry{Cert W}{Level (W)}{May 2029}{}" "\n"
            r"\certentry{Cert X}{Issuer -- Online course}{May 2030}{%" "\n"
            "  \\item Topic A\n  \\item Topic B\n}\n"
            "\\rsection{Hobbies}\n")
        self.assertEqual(right['certs'], [
            {'title': 'Cert W', 'sub': 'Level (W)', 'date': 'May 2029', 'items': []},
            {'title': 'Cert X', 'sub': 'Issuer \u2013 Online course', 'date': 'May 2030',
             'items': ['Topic A', 'Topic B']}])

    def test_exp_fr_keys(self):
        exp = [{'company': c} for c in ('Metrolab Technology SA | Switzerland', 'Ottobock | Germany',
                                         'Ottobock | Germany', 'Inria \u2013 LIRMM | France')]
        self.assertEqual(tex_watch.exp_fr_keys(exp),
                         ['Metrolab Technology SA', 'Ottobock_1', 'Ottobock_2', 'Inria'])

    def test_parse_contact_location_and_permit(self):
        left = tex_watch._parse_left(
            "\\lsection{Contact}\n"
            r"\noindent{\small\faEnvelope\ \href{mailto:a@b.c}{a@b.c}}\par" "\n"
            r"\noindent{\small\faMapMarker\ Town (Region)}\par" "\n"
            r"\noindent{\small\faIdCard\ Permit X (detail)}\par" "\n")
        self.assertEqual(left['contact'], [
            ('email', 'a@b.c', 'mailto:a@b.c'),
            ('location', 'Town (Region)', None),
            ('permit', 'Permit X (detail)', None)])

if __name__ == '__main__':
    unittest.main()
