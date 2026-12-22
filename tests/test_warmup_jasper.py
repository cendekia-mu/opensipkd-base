import os
import tempfile
import unittest
from unittest.mock import patch

import pyreportjasper
from opensipkd.base import warmup_jasper


class WarmupJasperTests(unittest.TestCase):
    def test_jvm_options_are_split_when_java_home_env_is_missing(self):
        java_home = "/usr/lib/jvm/java-17-openjdk-amd64"
        with patch("opensipkd.base.jpype.isJVMStarted", return_value=False):
            with patch("opensipkd.base.jpype.startJVM") as start_jvm:
                with patch.dict(os.environ, clear=True):
                    warmup_jasper({
                        "jasper.java_home": java_home,
                        "jasper.jvm_opts": "-Xms256m -Xmx512m",
                    })

                    self.assertEqual(os.environ["JAVA_HOME"], java_home)
                    self.assertNotIn("JAVA_TOOL_OPTIONS", os.environ)

        args, _ = start_jvm.call_args
        self.assertEqual(args, ("-Xms256m", "-Xmx512m"))

    def test_jdbc_driver_directory_is_added_to_classpath(self):
        with tempfile.TemporaryDirectory() as jdbc_dir:
            with patch("opensipkd.base.jpype.isJVMStarted", return_value=False):
                with patch("opensipkd.base.jpype.startJVM") as start_jvm:
                    warmup_jasper({
                        "jasper.jdbc_dir": jdbc_dir,
                        "jasper.jvm_opts": "",
                    })

            _, kwargs = start_jvm.call_args
            self.assertEqual(
                kwargs["classpath"],
                [
                    os.path.join(os.path.dirname(pyreportjasper.__file__), "libs", "*"),
                    os.path.join(jdbc_dir, "*"),
                ],
            )


if __name__ == "__main__":
    unittest.main()
