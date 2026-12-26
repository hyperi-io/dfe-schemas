#  Project:      dfe-schemas
#  File:         tests/test_tokenizers.py
#  Purpose:      Every declared text-index tokenizer is one ClickHouse accepts
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""ClickHouse renamed every text-index tokenizer, and a stale name is fatal.

The rename landed as a backward-incompatible change: `default` became
`splitByNonAlpha`, `ngram` became `ngrams`, `split` became `splitByString` and
`no_op` became `array`. A retired name does not degrade -- the server refuses
the CREATE with `Unknown tokenizer`, so the table never exists and the source
that needed it never lands a row.

The whole tree was migrated except two `index:` strings in the timeseries common
header, and those survived because the renderer dropped a column's declared
index and rendered the use_case template instead. The moment the engine started
honouring the declared string, every new source on the default profile failed to
deploy.

So this asserts the names rather than the rendering: a tokenizer is only ever
read by the server, and the server is the thing that refuses it.
"""

import re
from pathlib import Path

import pytest

import dfe_schemas
from tests.conftest import schema_yaml

ROOT = Path(dfe_schemas.schemas_root())

# Version-bound: `SELECT name FROM system.tokenizers` on ClickHouse 26.8.66.20,
# the version the tree targets. Re-read it off the server on a version bump,
# because a list wider than the server's permits what the server refuses.
VALID = frozenset(
    {
        "array",
        "asciiCJK",
        "chinese",
        "icu",
        "japanese",
        "keyword",
        "ngrambf_v1",
        "ngrams",
        "sparseGrams",
        "sparse_grams",
        "splitByNonAlpha",
        "splitByRegexp",
        "splitByString",
        "tokenbf_v1",
        "unicodeWord",
        "unicode_word",
    }
)

# Retired, and what each one became.
RETIRED = {
    "default": "splitByNonAlpha",
    "ngram": "ngrams",
    "split": "splitByString",
    "no_op": "array",
}

# `tokenizer = 'name'`, `"name"` or bare, with or without an argument list.
_TOKENIZER = re.compile(r"""tokenizer\s*=\s*['"]?(?P<name>[^'"\s(),]+)""")


# A YAML comment opens at the start of a line or after a space.
_COMMENT = re.compile(r"(^|\s)#.*$")


def _names(line: str) -> list[str]:
    """Return the tokenizers a line declares, its comment left out."""
    return [match.group("name") for match in _TOKENIZER.finditer(_COMMENT.sub("", line))]


@pytest.mark.parametrize(
    ("line", "names"),
    [
        pytest.param("type: text(tokenizer = ngrams(3))", ["ngrams"], id="declared"),
        pytest.param('type: text(tokenizer="default")', ["default"], id="quoted"),
        pytest.param("type: text  # tokenizer=splitByNonAlpha/keyword", [], id="trailing"),
        pytest.param("# tokenizer = default", [], id="whole_line"),
    ],
)
def test_a_tokenizer_named_in_a_comment_is_not_declared(line, names):
    assert _names(line) == names


def _declarations() -> list[tuple[Path, int, str]]:
    """Every tokenizer name declared anywhere in the schema tree, with its line."""
    found: list[tuple[Path, int, str]] = []
    for path in schema_yaml(ROOT):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            found.extend((path, number, name) for name in _names(line))
    return found


def test_the_tree_declares_at_least_one_tokenizer():
    """A regex that matches nothing would pass every assertion below."""
    assert _declarations(), "no tokenizer declaration found; the pattern has gone stale"


@pytest.mark.parametrize(("path", "number", "name"), _declarations())
def test_every_declared_tokenizer_is_one_the_server_accepts(path, number, name):
    """A retired name is refused at CREATE, so the table never exists."""
    replacement = RETIRED.get(name)
    assert replacement is None, (
        f"{path.relative_to(ROOT)}:{number} declares the retired tokenizer "
        f"{name!r}; ClickHouse renamed it to {replacement!r}"
    )
    assert name in VALID, (
        f"{path.relative_to(ROOT)}:{number} declares tokenizer {name!r}, which is "
        f"not one ClickHouse accepts; valid: {', '.join(sorted(VALID))}"
    )
