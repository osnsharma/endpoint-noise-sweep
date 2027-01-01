import contextlib
import io
import unittest

from endpoint.cli import build_parser, main


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_bench_exits_clean(self):
        code, text = run(["bench", "--utterances", "30"])
        self.assertEqual(code, 0)
        self.assertIn("30 utterances per room", text)

    def test_bench_reports_every_room(self):
        _, text = run(["bench", "--utterances", "30"])
        for room in ("quiet", "cafe", "street"):
            self.assertIn("%s: fastest usable setting" % room, text)

    def test_bench_admits_when_no_setting_works(self):
        _, text = run(["bench", "--utterances", "30"])
        self.assertIn("no setting met the budgets", text)

    def test_bench_closes_with_the_one_setting_comparison(self):
        _, text = run(["bench", "--utterances", "30"])
        self.assertIn("one setting everywhere", text)
        self.assertIn("would wait", text)

    def test_parser_requires_a_subcommand(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args([])


if __name__ == "__main__":
    unittest.main()
