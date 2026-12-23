"""Check a generated publicSuffixList.json before it can be proposed or merged.

Usage: python validate.py new.json [--current old.json] [--dat public_suffix_list.dat]
                          [--summary pr-body.md]
Exit code 0 means every check passed.
"""
import argparse
import json
import re
import sys

import gen

MIN_ENTRIES = 9000   # absolute floor
MAX_GROWTH = 0.10    # entry count may grow by at most 10 % against the current file
MAX_SHRINK = 0.03    # ... and shrink by at most 3 %
OWN_ENTRIES = 53     # size of custom-suffixes.txt; change both together
LIST_LIMIT = 50      # names shown per list in the pull request text

KEYS = {"entryType", "isIcann", "supportsWhois", "supportsHostnameHierarchy", "punycodePs"}
NAME = re.compile(r"[a-z0-9_-]+(\.[a-z0-9_-]+)*")
MARKERS = ["===BEGIN ICANN DOMAINS===", "===END ICANN DOMAINS===",
           "===BEGIN PRIVATE DOMAINS===", "===END PRIVATE DOMAINS==="]
PREFIX = {0: "", 1: "*.", 2: "!"}


def check_dat(text):
    """All four section markers, once each and in order (also catches a cut-off download)."""
    lines = text.splitlines()
    positions = []
    for marker in MARKERS:
        found = [i for i, line in enumerate(lines) if marker in line]
        if len(found) != 1:
            return ["download: marker %s found %d times, expected once" % (marker, len(found))]
        positions.append(found[0])
    if positions != sorted(positions):
        return ["download: section markers are out of order"]
    return []


def check_types(entries):
    if not isinstance(entries, list):
        return ["top level is not a list"]
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or set(e) != KEYS:
            return ["entry %d: wrong keys" % i]
        for key in KEYS - {"punycodePs"}:
            allowed = (0, 1, 2) if key == "entryType" else (0, 1)
            if type(e[key]) is not int or e[key] not in allowed:
                return ["entry %d: bad value for %s" % (i, key)]
        if not isinstance(e["punycodePs"], str) or not NAME.fullmatch(e["punycodePs"]):
            return ["entry %d: punycodePs is not a lower case ASCII name" % i]
    return []


def check_entries(entries, own):
    errors = []
    if len(entries) < MIN_ENTRIES:
        errors.append("%d entries, fewer than the floor of %d" % (len(entries), MIN_ENTRIES))

    if len(own) != OWN_ENTRIES or len(set(own)) != len(own):
        errors.append("custom-suffixes.txt must hold %d distinct names" % OWN_ENTRIES)
    tail = [{"entryType": 0, "isIcann": 0, "supportsWhois": 0,
             "supportsHostnameHierarchy": 0, "punycodePs": name} for name in own]
    if entries[-len(tail):] != tail:
        errors.append("the own entries are not all present, unchanged and last")

    aws = [e["punycodePs"] for e in entries if gen.AWS.search(e["punycodePs"])]
    if aws:
        errors.append("%d amazonaws entries present, first: %s" % (len(aws), aws[0]))

    # A name may appear twice only if the second copy is an own entry that the
    # public list has meanwhile added too. The own entry is last, so it wins.
    first_own = len(entries) - len(tail)
    seen, dups = {}, []
    for i, e in enumerate(entries):
        key = (e["entryType"], e["punycodePs"])
        if key in seen and not (seen[key] < first_own <= i):
            dups.append(PREFIX[key[0]] + key[1])
        seen[key] = i
    if dups:
        errors.append("%d duplicate entries, first: %s" % (len(dups), dups[0]))
    return errors


def check_change(entries, current):
    before, after = len(current), len(entries)
    change = (after - before) / float(before)
    if change > MAX_GROWTH or change < -MAX_SHRINK:
        return ["entry count %d -> %d (%+.1f %%) is outside -%d %% .. +%d %%" % (
            before, after, 100 * change, round(100 * MAX_SHRINK), round(100 * MAX_GROWTH))]
    return []


def summary(entries, current):
    """Pull request text. Only names that passed check_types reach it."""
    def names(items):
        return {PREFIX[e["entryType"]] + e["punycodePs"] for e in items}

    old, new = names(current), names(entries)
    out = ["Automated refresh of `publicSuffixList.json` from "
           "https://publicsuffix.org/list/public_suffix_list.dat.",
           "",
           "**Warning: merging this goes live for consumers within 24 hours, "
           "without any further step.**",
           "",
           "Entries: %d before, %d after." % (len(current), len(entries))]
    for title, items in (("Added", sorted(new - old)), ("Removed", sorted(old - new))):
        out += ["", "### %s suffixes: %d" % (title, len(items))]
        if items:
            out += ["", "```"] + items[:LIST_LIMIT] + ["```"]
        if len(items) > LIST_LIMIT:
            out.append("... and %d more, see the diff." % (len(items) - LIST_LIMIT))
    return "\n".join(out) + "\n"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("new")
    parser.add_argument("--current")
    parser.add_argument("--dat")
    parser.add_argument("--summary", help="write pull request text here (needs --current)")
    args = parser.parse_args(argv)
    if args.summary and not args.current:
        parser.error("--summary needs --current")

    errors = []
    if args.dat:
        with open(args.dat, encoding="utf-8") as f:
            errors += check_dat(f.read())
    entries = current = None
    try:
        entries = load(args.new)
        current = load(args.current) if args.current else None
    except (OSError, ValueError) as exc:
        errors.append("cannot read JSON: %s" % exc)
    else:
        type_errors = check_types(entries)
        errors += type_errors
        if not type_errors:
            errors += check_entries(entries, gen.CUSTOM)
            if current is not None:
                errors += check_change(entries, current)

    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    print("OK: %d entries%s" % (
        len(entries), "" if current is None else " (current file: %d)" % len(current)))
    if args.summary:
        with open(args.summary, "w", encoding="utf-8", newline="\n") as f:
            f.write(summary(entries, current))
    return 0


if __name__ == "__main__":
    sys.exit(main())
