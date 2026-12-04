import unittest
from unittest import mock
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import tex_watch

class TestRenderHtml(unittest.TestCase):
    def test_render_html_minimal(self):
        # Minimal data dict for rendering
        data = {
            'name': 'Test Name',
            'subtitle': 'Subtitle',
            'left': {
                'profile': 'Profile',
                'contact': [],
                'languages': [],
                'cert_sidebar': {'title': '', 'title_href': '', 'sub': '', 'sub_href': '', 'date': ''},
                'skills': [],
                'traits': []
            },
            'right': {
                'experience': [],
                'education': [],
                'cert_bullets': []
            },
            'hobbies': '',
            'nationalities': '',
            'permits': ''
        }
        html = tex_watch.render_html(data)
        self.assertIn('<html', html)
        self.assertIn('Test Name', html)
        self.assertIn('Subtitle', html)

    def test_render_extra_certifications(self):
        cert = {'title': 'Cert X', 'sub': 'Issuer<br/>Online course', 'date': 'May 2030',
                'items': ['Topic A']}
        data = {
            'name': 'Test Name',
            'subtitle': 'Subtitle',
            'left': {
                'profile': 'Profile',
                'contact': [],
                'languages': [],
                'cert_sidebar': {'title': '', 'title_href': '', 'sub': '', 'sub_href': '', 'date': ''},
                'cert_extra': [cert],
                'skills': [],
                'traits': []
            },
            'right': {
                'experience': [],
                'education': [],
                'cert_bullets': [],
                'cert_entries': [cert]
            },
            'hobbies': '',
            'nationalities': '',
            'permits': ''
        }
        with mock.patch.dict(tex_watch.CERT_URLS, {'Cert X': 'https://example.org/x'}):
            html = tex_watch.render_html(data)
        # sidebar title + right-column EN span + right-column FR span (no FR mapping → EN kept)
        self.assertEqual(html.count('Cert X'), 3)
        self.assertEqual(html.count('href="https://example.org/x"'), 3)
        self.assertEqual(html.count('Topic A'), 2)   # EN + FR (fallback) in the bullet list
        self.assertIn('Issued: May 2030', html)
        self.assertIn('Délivré : May 2030', html)

    def test_render_contact_location_and_permit_bilingual(self):
        data = {
            'name': 'Test Name',
            'subtitle': 'Subtitle',
            'left': {
                'profile': 'Profile',
                'contact': [('location', 'Town (Region)', None), ('permit', 'Permit X', None)],
                'languages': [],
                'cert_sidebar': {'title': '', 'title_href': '', 'sub': '', 'sub_href': '', 'date': ''},
                'skills': [],
                'traits': []
            },
            'right': {'experience': [], 'education': [], 'cert_bullets': []},
            'hobbies': '',
            'nationalities': '',
            'permits': ''
        }
        with mock.patch.dict(tex_watch.FR, {'contact_fr': {'Town (Region)': 'Commune (Région)'}}):
            html = tex_watch.render_html(data)
        self.assertIn('<span class="lang-en">Town (Region)</span><span class="lang-fr">Commune (Région)</span>', html)
        # no FR mapping → EN text kept in the FR span
        self.assertIn('<span class="lang-en">Permit X</span><span class="lang-fr">Permit X</span>', html)

if __name__ == '__main__':
    unittest.main()
