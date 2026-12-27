from __future__ import annotations

import typing

from nodnod.utils.is_composable import is_composable

if typing.TYPE_CHECKING:
    from nodnod.interface.composable import Composable
    from nodnod.node.node import Node


def is_node(obj: typing.Any, /) -> typing.TypeIs["type[Node]"]:
    from nodnod.node.node import Node

    return isinstance(obj, type) and issubclass(obj, Node)


def first_arg_is_composable(generic_alias: typing.Any, /) -> typing.TypeIs["type[Composable]"]:
    return (
        is_composable(typing.get_origin(first_arg := args[0]) or first_arg)
        if (args := typing.get_args(generic_alias))
        else False
    )


__all__ = ("is_node", "first_arg_is_composable")
