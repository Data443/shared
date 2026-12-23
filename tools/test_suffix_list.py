import contextlib
import io
import json
import os
import tempfile
import unittest

import gen
import validate

DAT = """// ===BEGIN ICANN DOMAINS===
// a comment

com
*.ck
!www.ck
\u0440\u0444
b\u00fccher.example
// ===END ICANN DOMAINS===
// ===BEGIN PRIVATE DOMAINS===
uk.com
github.io
amazonaws.com
s3.amazonaws.com
*.compute.amazonaws.com.cn
notamazonaws.com
dns-cloud.net
// ===END PRIVATE DOMAINS===
"""


def entry(name, kind=0, icann=0, whois=0, hierarchy=1):
    return {"entryType": kind, "isIcann": icann, "supportsWhois": whois,
            "supportsHostnameHierarchy": hierarchy, "punycodePs": name}


class GenTest(unittest.TestCase):
    def setUp(self):
        self.out = gen.gen(DAT)
        self.public = self.out[:-len(gen.CUSTOM)]

    def test_public_entries(self):
        self.assertEqual(self.public, [
            entry("com", icann=1, whois=1),
            entry("ck", kind=1, icann=1, whois=1),
            entry("www.ck", kind=2, icann=1, whois=1),
            entry("xn--p1ai", icann=1, whois=1),
            entry("xn--bcher-kva.example", icann=1, whois=1),
            entry("uk.com", whois=1),
            entry("github.io"),
            entry("notamazonaws.com"),
            entry("dns-cloud.net"),
        ])

    def test_own_entries_are_last(self):
        self.assertEqual(self.out[-len(gen.CUSTOM):],
                         [entry(name, hierarchy=0) for name in gen.CUSTOM])


def valid():
    public = [entry("s%d.example" % i, icann=1, whois=1) for i in range(validate.MIN_ENTRIES)]
    return public + [entry(name, hierarchy=0) for name in gen.CUSTOM]


class ValidateTest(unittest.TestCase):
    def run_on(self, new, current=None, dat=None, raw=None):
        with tempfile.TemporaryDirectory() as tmp:
            def put(name, text):
                path = os.path.join(tmp, name)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                return path
            argv = [put("new.json", json.dumps(new) if raw is None else raw)]
            if current is not None:
                argv += ["--current", put("current.json", json.dumps(current))]
            if dat is not None:
                argv += ["--dat", put("list.dat", dat)]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = validate.main(argv)
            return code, out.getvalue()

    def assert_fails(self, text, *args, **kwargs):
        code, out = self.run_on(*args, **kwargs)
        self.assertEqual(code, 1, out)
        self.assertIn(text, out)

    def test_valid(self):
        code, out = self.run_on(valid(), current=valid(), dat=DAT)
        self.assertEqual(code, 0, out)

    def test_bad_json_keys_and_types(self):
        self.assert_fails("cannot read JSON", None, raw="[{")
        self.assert_fails("top level", {})
        self.assert_fails("wrong keys", [{"punycodePs": "com"}])
        self.assert_fails("bad value", [entry("com", icann=None)])
        self.assert_fails("bad value", [entry("com", icann=True)])
        self.assert_fails("ASCII name", [entry("Com")])
        self.assert_fails("ASCII name", [entry("a b")])

    def test_floor(self):
        self.assert_fails("floor", valid()[100:])

    def test_count_change(self):
        new = valid()
        self.assert_fails("outside", new, current=new[:int(len(new) * 0.85)])
        self.assert_fails("outside", new, current=new + new[:400])

    def test_own_entries(self):
        new = valid()
        self.assert_fails("own entries", new[:-1])
        self.assert_fails("own entries", new + [entry("late.example")])

    def test_amazonaws(self):
        for name in ("amazonaws.com", "s3.amazonaws.com.cn"):
            self.assert_fails("amazonaws", [entry(name)] + valid())

    def test_missing_marker(self):
        for marker in validate.MARKERS:
            self.assert_fails("marker", valid(), dat=DAT.replace(marker, ""))

    def test_duplicates(self):
        self.assert_fails("duplicate", [entry("s1.example")] + valid())
        # Public copy of an own entry is allowed, a second public copy is not.
        own = entry(gen.CUSTOM[0])
        self.assertEqual(self.run_on([own] + valid())[0], 0)
        self.assert_fails("duplicate", [own, own] + valid())
        # Same name with another entry type is a different rule.
        self.assertEqual(self.run_on([entry("s1.example", kind=1)] + valid())[0], 0)

    def test_summary_is_bounded(self):
        text = validate.summary(valid(), [])
        self.assertIn("within 24 hours", text)
        self.assertIn("and %d more" % (len(valid()) - validate.LIST_LIMIT), text)
        self.assertLess(len(text.splitlines()), 2 * validate.LIST_LIMIT)


if __name__ == "__main__":
    unittest.main()
