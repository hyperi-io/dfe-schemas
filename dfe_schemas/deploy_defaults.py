#  Project:      dfe-schemas
#  File:         dfe_schemas/deploy_defaults.py
#  Purpose:      The settings a table with a JSON column carries
#  Language:     Python
#
#  License:      BUSL-1.1
#  Copyright:    (c) 2026 HYPERI PTY LIMITED

"""The settings a table with a JSON column carries, declared once.

Every renderer of such a table emits ``JSON_TABLE_SETTINGS`` on every platform,
together with the platform-only settings :mod:`dfe_schemas.clickhouse` reads
from ``sql/platform.sql``, and dfe-engine reconciles both onto tables that exist.
"""

import re
from collections.abc import Iterable

from dfe_schemas.clickhouse import Platform, platform_json_settings

# MergeTree settings for a table with a JSON column: uncapped, a merge writes one
# stream per dynamic subcolumn, which map-shaped keys push past the server's
# memory limit.
JSON_TABLE_SETTINGS: dict[str, int] = {
    "merge_max_dynamic_subcolumns_in_wide_part": 64,
    # Fresh parts stay Compact, because merging Wide JSON parts runs out of memory.
    "min_bytes_for_wide_part": 256 << 20,
}

_QUOTED_LITERAL = re.compile(r"'(?:[^'\\]|\\.)*'")
_JSON_TYPE = re.compile(r"\bJSON\b", re.IGNORECASE)


def json_table_settings(column_types: Iterable[str], *, platform: Platform) -> dict[str, int]:
    """The SETTINGS a table carries for its JSON columns, given every column's type.

    :data:`JSON_TABLE_SETTINGS` plus *platform*'s own JSON settings when any type
    is or wraps ``JSON``, and empty otherwise. Quoted literals are dropped first,
    so an ``Enum8('JSON' = 1)`` label does not read as a JSON column.

    Args:
        column_types: The full ClickHouse type of each column, as rendered.
        platform: The ClickHouse platform the table is created on.

    Returns:
        Setting name to value, ready for the table's ``SETTINGS`` clause.
    """
    for ch_type in column_types:
        if _JSON_TYPE.search(_QUOTED_LITERAL.sub("", ch_type)):
            return {**JSON_TABLE_SETTINGS, **platform_json_settings(platform)}
    return {}
