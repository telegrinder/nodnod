import typing

if typing.TYPE_CHECKING:
    from nodnod.interface.composable import Composable


def is_composable(obj: typing.Any, /) -> typing.TypeIs["type[Composable]"]:
    return hasattr(obj, "__compose__")


__all__ = ("is_composable",)
