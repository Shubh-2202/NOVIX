import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

INTERPRETER = Path(__file__).with_name("novix.py")


class NovixRegressionTests(unittest.TestCase):
    def run_novix(self, program):
        source = textwrap.dedent(program).strip() + "\n"
        with tempfile.NamedTemporaryFile("w", suffix=".nvx", encoding="utf-8", delete=False) as file:
            file.write(source)
            filename = file.name
        try:
            return subprocess.run(
                [sys.executable, str(INTERPRETER), filename],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        finally:
            Path(filename).unlink(missing_ok=True)

    def test_arithmetic_and_output(self):
        result = self.run_novix('''
            import novix.stdf
            total = 10 + 5 * 2
            out(total)
        ''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "20")

    def test_function_and_return(self):
        result = self.run_novix('''
            import novix.stdf
            fn add(a, b) {
                return a + b
            }
            out(add(12, 8))
        ''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "20")

    def test_array_operations(self):
        result = self.run_novix('''
            import novix.stdf
            values = [10, 20, 30]
            values[1] = 99
            out(values[1])
        ''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "99")

    def test_interpolated_string(self):
        result = self.run_novix('''
            import novix.stdf
            name = "NOVIX"
            out(f "Hello `name`")
        ''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "Hello NOVIX")

    def test_exception_catch_finally(self):
        result = self.run_novix('''
            import novix.stdf
            try {
                throw "oops"
            }
            catch(error) {
                out(error)
            }
            finally {
                out("done")
            }
        ''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.splitlines(), ["oops", "done"])

    def test_missing_required_import_reports_error(self):
        result = self.run_novix('''
            out("should not run")
        ''')
        self.assertIn("NOVIX ERROR:", result.stdout)
        self.assertIn("import novix.stdf", result.stdout)
        self.assertNotIn("should not run", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
