from __future__ import annotations

import types
import typing
from functools import cache

from kungfu import Some

from nodnod.error import NodeBuildError
from nodnod.interface.is_node import first_arg_is_composable
from nodnod.utils.create_node import create_base_node, create_node
from nodnod.utils.is_union import is_union as ann_is_union
from nodnod.utils.repr_type import type_repr

if typing.TYPE_CHECKING:
    from nodnod.node.node import Node

_NONE_NODE: type[Node] | None = None
NONE_TYPES: typing.Final = frozenset({None, type(None)})


def is_union(obj: typing.Any, /) -> typing.TypeIs[types.UnionType]:
    return ann_is_union(obj) and first_arg_is_composable(obj)


def get_none_node() -> type[Node]:
    global _NONE_NODE

    if _NONE_NODE is not None:
        return _NONE_NODE

    _NONE_NODE = node = create_base_node(
        "NoneNode",
        tuple(),
        dict(
            __map__={},
            __compose_names_by_type__={},
            __dependencies__=set(),
            __injections__=set(),
            __initialize__=lambda _: None,
            __module__=__name__,
        ),
    )
    setattr(node, "__traverse__", [node])
    setattr(node, "__type__", node)
    return node


@cache
def get_injected_node(injected_type: typing.Any) -> type[Node]:
    node = create_base_node(
        f"InjectedNode[{type_repr(injected_type)}]",
        tuple(),
        dict(
            __dependencies__=set(),
            __injections__={injected_type},
            __initialize__=lambda values: next(iter(values)).value,
            __module__=__name__,
        ),
    )
    setattr(node, "__traverse__", [node])
    setattr(node, "__type__", node)
    return node


@cache
def create_union_node(union: types.UnionType, /) -> type[Node]:
    from nodnod.interface.either import SequentialEither
    from nodnod.node.adapter import adapt

    args = typing.get_args(union)
    if not args:
        raise NodeBuildError("Union must have at least one type argument.")

    is_optional = False
    either: list[type[Node]] = list()

    for arg in args:
        if arg in NONE_TYPES:
            is_optional = True
            continue

        match adapt(arg, arg, arg):
            case Some((dependency, _)):
                either.append(dependency)
            case _:
                either.append(get_injected_node(arg))

    if is_optional:
        either.append(get_none_node())

    return create_node(
        "UnionNode[{}]".format(", ".join(type_repr(arg) for arg in args)),
        SequentialEither,
        (),
        dict(
            is_scalar=True,
            __type__=union,
            __either__=tuple(either),
            __module__=__name__,
        ),
    )


__all__ = ("create_union_node", "is_union")
