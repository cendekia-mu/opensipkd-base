import re
import unittest
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from wsgiref.util import setup_testing_defaults

from pyramid.config import Configurator

from opensipkd.base.widgets.widget_os import TextInputWidget
from opensipkd.detable.widget import TableWidget


ROOT = Path(__file__).resolve().parents[1]


class StaticAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = Configurator()
        config.add_static_view("static", "opensipkd.base:static")
        cls.app = config.make_wsgi_app()

    def get_asset(self, path):
        environ = {}
        setup_testing_defaults(environ)
        environ["PATH_INFO"] = "/" + path
        environ["wsgi.input"] = BytesIO()
        response = {}

        def start_response(status, headers, exc_info=None):
            response["status"] = status

        result = self.app(environ, start_response)
        try:
            body = b"".join(result)
        finally:
            if hasattr(result, "close"):
                result.close()
        self.assertEqual("200 OK", response["status"], path)
        return body

    def test_template_and_widget_assets_are_served(self):
        template = ROOT / "opensipkd" / "base" / "views" / "templates" / "base5.pt"
        paths = set(re.findall(r"static/v5/[\w./-]+", template.read_text(encoding="utf-8")))
        for widget in (TextInputWidget, TableWidget):
            for assets in widget.requirements:
                if isinstance(assets, dict):
                    for resources in assets.values():
                        paths.update(path.split(":", 1)[1] for path in resources)

        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(self.get_asset(path))

    def test_bootstrap_icons_font_is_served_from_stylesheet_url(self):
        template = ROOT / "opensipkd" / "base" / "views" / "templates" / "base5.pt"
        stylesheet = re.search(
            r"static/v5/[\w./-]*bootstrap-icons\.min\.css",
            template.read_text(encoding="utf-8"),
        )
        self.assertIsNotNone(stylesheet)
        stylesheet_path = stylesheet.group()
        css = self.get_asset(stylesheet_path).decode("utf-8")
        font_url = re.search(r'url\("([^"]+\.woff2[^"]*)"\)', css)
        self.assertIsNotNone(font_url)
        font_path = urlsplit(urljoin("/" + stylesheet_path, font_url.group(1))).path
        self.assertTrue(self.get_asset(font_path.lstrip("/")))


if __name__ == "__main__":
    unittest.main()
