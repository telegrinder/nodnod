import types
import typing

UNION_TYPES: typing.Final = frozenset((typing.Union, types.UnionType))


def is_union(annotation: typing.Any, /) -> bool:
    return typing.get_origin(annotation) in UNION_TYPES


__all__ = ("is_union",)
