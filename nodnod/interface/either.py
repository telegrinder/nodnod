import typing

import kungfu

from nodnod.compose import ComposeResponse
from nodnod.node.node import Node, get_node_type

if typing.TYPE_CHECKING:
    _Sum = kungfu.Sum[*tuple[typing.Any]]

else:
    _Sum = kungfu.Sum


class Either(Node, abstract=True):
    is_concurrent: bool
    is_scalar: bool = False

    __either__: tuple[type[Node], ...]

    def __init__(self, value: typing.Any):
        self.value = value

    @classmethod
    def __compose__(cls, node: _Sum) -> typing.Any:
        if cls.is_scalar:
            return node.v.value
        return cls(node.v.value)

    @classmethod
    def __initialize__(cls, nodes: set[Node]) -> ComposeResponse:
        return cls.__compose__(_Sum(next(iter(nodes))))

    def __init_subclass__(cls, abstract: bool = False, is_concurrent: bool = False) -> None:
        cls.is_concurrent = getattr(cls, "is_concurrent", is_concurrent)

        if not abstract:
            if cls.is_concurrent is True:
                # All nodes are listed as linked for is_concurrent (racing) disjunction
                cls.__dependencies__ = set(cls.__either__)
            else:
                # Only first node must be resolved to make the first check.
                # The next nodes will be set as dependency sequentially
                cls.__dependencies__ = {cls.__either__[0]}

            cls.__type__ = get_node_type(cls, default=cls)
            cls.__injections__ = set()


class SequentialEither(Either, abstract=True):
    pass


class ConcurrentEither(Either, abstract=True, is_concurrent=True):
    pass


__all__ = ("ConcurrentEither", "Either", "SequentialEither")
