import typing

from nodnod.node.node import Node

@typing.dataclass_transform()
class DataNode(Node): ...

__all__ = ("DataNode",)
