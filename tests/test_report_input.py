import os
import unittest

import opensipkd.base
from opensipkd.base.tools.report import _resolve_report_input


class ReportInputTests(unittest.TestCase):
    def test_windows_drive_path_is_not_treated_as_module(self):
        path = r"C:\reports\users.jrxml"
        self.assertEqual(_resolve_report_input(path), path)

    def test_posix_absolute_path_is_preserved(self):
        path = "/srv/reports/users.jrxml"
        self.assertEqual(_resolve_report_input(path), path)

    def test_module_resource_resolves_relative_to_module(self):
        path = "opensipkd.base:/reports/users.jrxml"
        expected = os.path.join(
            os.path.dirname(opensipkd.base.__file__),
            "reports",
            "users.jrxml",
        )
        self.assertEqual(_resolve_report_input(path), expected)

    def test_empty_input_is_rejected(self):
        with self.assertRaises(ValueError):
            _resolve_report_input("")


if __name__ == "__main__":
    unittest.main()
