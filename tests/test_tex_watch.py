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

    def test_parse_sidebar_cert_title_with_nested_braces(self):
        # \textregistered{} inside \textbf{...} must not cut the title short
        left = tex_watch._parse_left(
            "\\lsection{Certifications}\n"
            r"{\small\color{dark}\textbf{iSAQB\textregistered{} CPSA-F}\par" "\n")
        self.assertEqual(left['cert_sidebar']['title'], 'iSAQB\u00ae CPSA-F')

    def test_parse_extra_certifications(self):
        left = tex_watch._parse_left(
            "\\lsection{Certifications}\n"
            r"\lcertitem{Cert X}{Issuer\\Online course}{May 2030}" "\n")
        self.assertEqual(left['cert_extra'], [
            {'title': 'Cert X', 'sub': 'Issuer<br/>Online course', 'date': 'May 2030', 'items': []}])
        right = tex_watch._parse_right(
            "\\rsection{Certifications}\n"
            "\\begin{itemize}\n  {\\small\n  \\item Main topic\n  }\n\\end{itemize}\n"
            r"\certentry{Cert X}{Issuer -- Online course}{May 2030}{%" "\n"
            "  \\item Topic A\n  \\item Topic B\n}\n"
            "\\rsection{Hobbies}\n")
        self.assertEqual(right['cert_entries'], [
            {'title': 'Cert X', 'sub': 'Issuer \u2013 Online course', 'date': 'May 2030',
             'items': ['Topic A', 'Topic B']}])
        # \certentry items must not leak into the first (iSAQB) entry's bullet list
        self.assertEqual(right['cert_bullets'], ['Main topic'])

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
