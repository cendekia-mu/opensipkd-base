import os
import tempfile
import unittest
from unittest.mock import patch

from opensipkd.base.tools.report import _ensure_compiled_report, jasper_compile


class JasperCompileCacheTests(unittest.TestCase):
    def test_missing_compiled_report_is_compiled(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "users.jrxml")
            with open(source, "w") as report:
                report.write("<jasperReport/>")

            with patch("opensipkd.base.tools.report.jasper_compile") as compile_report:
                compiled = _ensure_compiled_report(source)

            compile_report.assert_called_once_with(source)
            self.assertEqual(compiled, os.path.join(directory, "users.jasper"))

    def test_stale_compiled_report_is_recompiled(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "users.jrxml")
            compiled = os.path.join(directory, "users.jasper")
            for path in (source, compiled):
                with open(path, "w") as report:
                    report.write("")
            os.utime(source, ns=(2_000_000_000, 2_000_000_000))
            os.utime(compiled, ns=(1_000_000_000, 1_000_000_000))

            with patch("opensipkd.base.tools.report.jasper_compile") as compile_report:
                _ensure_compiled_report(source)

            compile_report.assert_called_once_with(source)

    def test_current_compiled_report_is_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "users.jrxml")
            compiled = os.path.join(directory, "users.jasper")
            for path in (source, compiled):
                with open(path, "w") as report:
                    report.write("")
            os.utime(source, ns=(1_000_000_000, 1_000_000_000))
            os.utime(compiled, ns=(2_000_000_000, 2_000_000_000))

            with patch("opensipkd.base.tools.report.jasper_compile") as compile_report:
                result = _ensure_compiled_report(source)

            compile_report.assert_not_called()
            self.assertEqual(result, compiled)

    def test_compile_configures_input_before_compiling(self):
        with patch("opensipkd.base.tools.report.PyReportJasper") as pyreportjasper:
            jasper_compile("users.jrxml")

        pyreportjasper.return_value.config.assert_called_once_with("users.jrxml")
        pyreportjasper.return_value.compile.assert_called_once_with(write_jasper=True)


if __name__ == "__main__":
    unittest.main()
