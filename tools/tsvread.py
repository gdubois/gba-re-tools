"""One TSV row reader: comment/blank skip, tab split, optional width check.

gapfold, retrans_gap and retrans_merge each carried their own copy of the
skip/split/width loop; this is the shared reader (game-agnostic: pure text
columns, no game table). ncols None accepts any width.
"""


def read_rows(path, ncols=None):
    """[(lineno, fields)] for every data row of a TSV; lineno is 1-based."""
    rows = []
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if line.startswith("#") or not line.strip():
            continue
        fields = line.rstrip("\n").split("\t")
        if ncols is not None and len(fields) != ncols:
            raise SystemExit("%s line %d: %d columns, expected %d" % (path, i, len(fields), ncols))
        rows.append((i, fields))
    return rows