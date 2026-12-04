import unittest
from unittest import mock
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import tex_watch


def minimal_data(**left_extra):
    left = {'profile': 'Profile', 'contact': [], 'languages': [], 'certs': [], 'skills': [], 'traits': []}
    left.update(left_extra)
    return {
        'name': 'Test Name',
        'subtitle': 'Subtitle',
        'left': left,
        'right': {'experience': [], 'education': [], 'certs': []},
        'hobbies': '',
        'nationalities': '',
        'permits': '',
    }


class TestRenderHtml(unittest.TestCase):
    def test_render_html_minimal(self):
        html = tex_watch.render_html(minimal_data())
        self.assertIn('<html', html)
        self.assertIn('Test Name', html)
        self.assertIn('Subtitle', html)

    def test_render_head_metadata(self):
        html = tex_watch.render_html(minimal_data(profile='First sentence here. Second one.'))
        self.assertIn('<title>Test Name – Subtitle</title>', html)
        self.assertIn('<meta name="description" content="First sentence here. CV in English and French." />', html)
        self.assertIn(f'<link rel="canonical" href="{tex_watch.SITE_URL}" />', html)
        self.assertIn('<meta property="og:title" content="Test Name – Subtitle" />', html)
        self.assertNotIn('http-equiv', html)

    def test_render_extra_certifications(self):
        cert = {'title': 'Cert X', 'sub': 'Issuer<br/>Online course', 'date': 'May 2030',
                'items': ['Topic A']}
        data = minimal_data(certs=[cert])
        data['right']['certs'] = [cert]
        with mock.patch.dict(tex_watch.CERT_URLS, {'Cert X': 'https://example.org/x'}):
            html = tex_watch.render_html(data)
        # sidebar title + right-column EN span + right-column FR span (no FR mapping → EN kept)
        self.assertEqual(html.count('Cert X'), 3)
        # sidebar title link + one right-column link around both language spans
        self.assertEqual(html.count('href="https://example.org/x"'), 2)
        self.assertEqual(html.count('Topic A'), 2)   # EN + FR (fallback) in the bullet list
        self.assertIn('Issued: May 2030', html)
        self.assertIn('Obtenue en May 2030', html)   # no FR mapping → EN date kept as is

    def test_render_certification_french_date_and_no_empty_list(self):
        cert = {'title': 'Cert Y', 'sub': 'Level', 'date': 'September 2024', 'items': []}
        data = minimal_data(certs=[cert])
        data['right']['certs'] = [cert]
        html = tex_watch.render_html(data)
        self.assertIn('Obtenue en septembre 2024', html)                  # sidebar: running text
        self.assertIn('<span class="lang-fr" lang="fr">Septembre 2024</span>', html)   # date column
        self.assertNotIn('<ul class="cert-right-desc">', html)

    def test_render_contact_location_and_permit_bilingual(self):
        data = minimal_data(contact=[('location', 'Town (Region)', None), ('permit', 'Permit X', None)])
        with mock.patch.dict(tex_watch.FR, {'contact_fr': {'Town (Region)': 'Commune (Région)'}}):
            html = tex_watch.render_html(data)
        self.assertIn('<span class="lang-en" lang="en">Town (Region)</span>'
                      '<span class="lang-fr" lang="fr">Commune (Région)</span>', html)
        # no FR mapping → EN text kept in the FR span
        self.assertIn('<span class="lang-en" lang="en">Permit X</span>'
                      '<span class="lang-fr" lang="fr">Permit X</span>', html)

    def test_render_phone_is_a_tel_link(self):
        html = tex_watch.render_html(minimal_data(contact=[('phone', '+33 (0)6 09 02', None)]))
        self.assertIn('<a href="tel:+3360902">', html)

    def test_render_headings_and_decorative_glyphs(self):
        html = tex_watch.render_html(minimal_data(skills=['Skill A']))
        self.assertIn('<h2 class="lsection-title">', html)
        self.assertIn('<h2 class="rsection-title">', html)
        self.assertIn('<span class="skill-bullet" aria-hidden="true">', html)
        self.assertIn('alt=""', html)


class TestHtmlHelpers(unittest.TestCase):
    def test_html_escape_keeps_entities(self):
        self.assertEqual(tex_watch.html_escape('R&amp;D & <b>"x"&nbsp;'),
                         'R&amp;D &amp; &lt;b&gt;&quot;x&quot;&nbsp;')

    def test_tel_href(self):
        self.assertEqual(tex_watch.tel_href('+33 (0)6 09 02 33 50'), 'tel:+33609023350')

    def test_finalize_marks_languages_and_spaces_french_only(self):
        html = '<span class="lang-en">a : b</span><span class="lang-fr">a : b ; c ?</span>'
        self.assertEqual(tex_watch._finalize(html),
                         '<span class="lang-en" lang="en">a : b</span>'
                         '<span class="lang-fr" lang="fr">a&nbsp;: b&#8239;; c&#8239;?</span>')


if __name__ == '__main__':
    unittest.main()
