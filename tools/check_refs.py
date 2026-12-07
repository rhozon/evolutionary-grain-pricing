"""Look up each candidate reference on Crossref and print the best match.

Usage: python tools/check_refs.py docs/refs_candidates.tsv > docs/refs_checked.tsv
Input: tab-separated key, expected year, free-text citation.
Output: key, expected year, found year, score, DOI, container, found title.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "refcheck/1.0 (academic reference verification)"}


def year_of(it):
    return str((it.get("issued", {}).get("date-parts") or [[""]])[0][0])


def lookup(text, year):
    q = urllib.parse.urlencode({"query.bibliographic": text, "rows": 5,
                                "select": "DOI,title,issued,container-title,score,type"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    "https://api.crossref.org/works?" + q, headers=UA), timeout=40) as r:
                items = json.load(r)["message"]["items"]
            break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(10 * (attempt + 1))
    else:
        raise RuntimeError("rate limited")
    same = [it for it in items if year_of(it) == year]
    return (same or items or [None])[0]


def main(path):
    sys.stdout.reconfigure(encoding="utf-8")
    for line in open(path, encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        key, year, text = line.rstrip("\n").split("\t")
        try:
            it = lookup(text, year)
        except Exception as e:  # network trouble: report, keep going
            print("\t".join([key, year, "", "", "", "", "ERROR " + str(e)]))
            continue
        if it is None:
            print("\t".join([key, year, "", "", "", "", "NO MATCH"]))
            continue
        y = year_of(it)
        print("\t".join([key, year, y, str(round(it.get("score", 0))), it.get("DOI", ""),
                         (it.get("container-title") or [""])[0], (it.get("title") or [""])[0]]))
        sys.stdout.flush()
        time.sleep(1.5)


if __name__ == "__main__":
    main(sys.argv[1])
