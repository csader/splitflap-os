import importlib.util
import pathlib
import unittest
from unittest import mock


APP_PATH = pathlib.Path(__file__).resolve().parents[1] / "apps" / "nano" / "app.py"
spec = importlib.util.spec_from_file_location("nano_app", APP_PATH)
nano_app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nano_app)

GENESIS = "nano_3t6k35gi95xu6tergt6p69ck76ogmitsa8mnijtpxm9fkcm736xtoncuohr3"


def format_lines(*lines, cols=15):
    return "|".join(lines)


def rows3():
    return 3


def cols15():
    return 15


def fake_rpc(url, payload):
    if payload["action"] == "block_count":
        return {"count": "227349491", "cemented": "227349482", "unchecked": "9"}
    if payload["action"] == "account_balance":
        return {"balance": "1234500000000000000000000000000", "receivable": "100000000000000000000000000000"}
    raise AssertionError(payload)


class NanoAppTests(unittest.TestCase):
    def test_raw_to_xno(self):
        self.assertEqual(nano_app.raw_to_xno(10 ** 30), "1")
        self.assertEqual(nano_app.raw_to_xno("1234500000000000000000000000000"), "1.2345")
        self.assertEqual(nano_app.raw_to_xno(0), "0")

    def test_block_count_page(self):
        with mock.patch.object(nano_app, "_rpc", side_effect=fake_rpc):
            pages = nano_app.fetch({}, format_lines, rows3, cols15)
        self.assertEqual(pages, ["NANO NETWORK|227.3M BLOCKS|227.3M CONF"])

    def test_wallet_page(self):
        with mock.patch.object(nano_app, "_rpc", side_effect=fake_rpc):
            pages = nano_app.fetch({"nano_account": GENESIS}, format_lines, rows3, cols15)
        self.assertEqual(pages[1], "NANO WALLET|1.2345 XNO|+0.1 INCOMING")
        for page in pages:
            for line in page.split("|"):
                self.assertLessEqual(len(line), 15)

    def test_long_amounts_fit_the_row(self):
        def big(url, payload):
            if payload["action"] == "block_count":
                return {"count": "1", "cemented": "1"}
            return {"balance": str(1234567 * 10 ** 30 + 1234 * 10 ** 26), "receivable": str(2309418300 * 10 ** 24)}
        with mock.patch.object(nano_app, "_rpc", side_effect=big):
            pages = nano_app.fetch({"nano_account": GENESIS}, format_lines, rows3, cols15)
        self.assertEqual(pages[1], "NANO WALLET|1234567 XNO|+2309.4183 IN")

    def test_single_row_display(self):
        with mock.patch.object(nano_app, "_rpc", side_effect=fake_rpc):
            pages = nano_app.fetch({}, format_lines, lambda: 1, cols15)
        self.assertEqual(pages, ["XNO 227.3M BLKS"])

    def test_bad_address_is_not_sent_to_the_node(self):
        with mock.patch.object(nano_app, "_rpc", side_effect=fake_rpc) as rpc:
            pages = nano_app.fetch({"nano_account": "nano_123"}, format_lines, rows3, cols15)
        self.assertEqual(pages[1], "NANO WALLET|BAD ADDRESS|")
        self.assertEqual(rpc.call_count, 1)

    def test_node_error(self):
        with mock.patch.object(nano_app, "_rpc", side_effect=OSError("down")):
            pages = nano_app.fetch({}, format_lines, rows3, cols15)
        self.assertEqual(pages, ["NANO|ERROR|API FAIL"])


if __name__ == "__main__":
    unittest.main()
