# shared

## publicSuffixList.json

The [public suffix list](https://publicsuffix.org/) converted to the JSON format our
consumers read. **A change to this file on `main` goes live for consumers within 24 hours,
without any further step.**

Each entry:

| Key | Meaning |
|---|---|
| `punycodePs` | the suffix, in punycode |
| `entryType` | 0 normal, 1 wildcard (`*.`), 2 exception (`!`); the prefix is removed from the name |
| `isIcann` | 1 for the ICANN section, 0 for the private section and own entries |
| `supportsWhois` | 1 for ICANN entries and for the private registries listed in `tools/gen.py` |
| `supportsHostnameHierarchy` | 1 for entries from the public list, 0 for own entries |

Differences from the public list:

- All `amazonaws.com` and `amazonaws.com.cn` entries are dropped.
- The entries in `tools/custom-suffixes.txt` are appended at the end. If the public list
  contains one of them too, the own entry wins because it comes last.

## How it is updated

`.github/workflows/refresh-suffix-list.yml` runs every Monday, and on demand
(Actions tab, "Run workflow", on `main`). It downloads the list, generates the file,
validates it and, if it differs, opens or updates one pull request from the branch
`bot/public-suffix-list`. Nothing is merged automatically. The branch is overwritten on
each run, so do not add commits to it.

Validation (`tools/validate.py`) fails on:

- invalid JSON, wrong keys or value types;
- fewer than 9000 entries;
- an entry count more than 10 % above or 3 % below the current file;
- own entries missing, changed or not last, or not exactly 53 of them
  (`OWN_ENTRIES` must change together with `custom-suffixes.txt`);
- any `amazonaws.com` or `amazonaws.com.cn` entry;
- missing or misordered ICANN or private section markers in the download;
- duplicate entries, except own entries that are now public as well.

A failed check means a failed workflow run and no pull request. If a large change in the
public list is genuine, adjust the limits in a reviewed pull request.

Pull requests opened by the workflow do not start other workflows, so they show no checks;
the validation already ran before the pull request was created.

## Running locally

Python 3, standard library only:

```sh
python3 -m unittest discover -s tools
python3 tools/gen.py public_suffix_list.dat new.json
python3 tools/validate.py new.json --current publicSuffixList.json --dat public_suffix_list.dat
```

## The schedule can switch itself off

GitHub disables scheduled workflows in a public repository after 60 days without repository
activity. To re-enable it, open the Actions tab, select "Refresh public suffix list" and
press "Enable workflow", or run:

```sh
gh workflow enable refresh-suffix-list.yml
```
