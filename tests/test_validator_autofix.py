import unittest, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
from validate_draft import unsupported_line_numbers


class UnsupportedLineNumbers(unittest.TestCase):
    def test_single_extra_statement(self):
        self.assertEqual(unsupported_line_numbers(
            ['line 7 has no claim ids but is not the hook or the closing line (unsupported extra statement)']), {7})

    def test_body_and_extra_together(self):
        self.assertEqual(unsupported_line_numbers(
            ['body line 8 has no claim ids (unsupported factual line)',
             'line 9 has no claim ids but is not the hook or the closing line (unsupported extra statement)']), {8, 9})

    def test_any_other_error_disables_autofix(self):
        self.assertEqual(unsupported_line_numbers(
            ['line 7 has no claim ids but is not the hook or the closing line (unsupported extra statement)',
             'hook score 5/10 is below 7']), set())

    def test_empty(self):
        self.assertEqual(unsupported_line_numbers([]), set())


if __name__ == '__main__':
    unittest.main()
