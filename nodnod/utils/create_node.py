from __future__ import annotations

import types
import typing
from functools import cache

from nodnod.error import NodeBuildError
from nodnod.utils.is_composable import is_composable

if typing.TYPE_CHECKING:
    from nodnod.interface.composable import Composable
    from nodnod.node.node import Node


def create_node[T: Node](
    name: str,
    base_node: type[T],
    bases: tuple[typing.Any, ...],
    namespace: dict[str, typing.Any],
    **kwds: typing.Any,
) -> type[T]:
    return type(
        name,
        types.resolve_bases((*bases, base_node)),
        namespace,
        **kwds,
    )


def create_base_node(
    __name: str,
    __bases: tuple[typing.Any, ...] = (),
    __namespace: dict[str, typing.Any] | None = None,
    **kwds: typing.Any,
) -> type["Node"]:
    from nodnod.node.node import Node

    return create_node(
        __name,
        Node,
        __bases,
        __namespace if __namespace is not None else {},
        **kwds,
    )


@cache
def create_node_from_composable[T](composable: type[Composable[T]], /) -> type[Node[T]]:
    origin_composable = typing.get_origin(composable) or composable

    if not is_composable(origin_composable):
        raise NodeBuildError(f"`{composable.__name__}` does not implements a `__compose__` method.")

    return create_base_node(
        f"Node:{origin_composable.__name__}",
        (composable,),
        dict(
            __type__=composable,
            __compose__=origin_composable.__compose__,
            __module__=origin_composable.__module__,
        ),
    )


__all__ = ("create_node", "create_base_node", "create_node_from_composable")
