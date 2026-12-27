import kungfu

from nodnod.node.node import Node, get_node_type


class ResultNode[T, Err: BaseException](Node[kungfu.Result[T, Err]]):
    __from_node__: type[Node]
    __error__: type[Err] | tuple[type[Err], ...]

    def __init_subclass__(cls, abstract: bool = False) -> None:
        if not abstract:
            cls.__dependencies__ = {cls.__from_node__}
            cls.__injections__ = set()
            cls.__type__ = get_node_type(cls, default=cls)

    @classmethod
    def __compose__(cls, err: BaseException) -> kungfu.Pulse[BaseException]:
        try:
            raise err from None
        except cls.__error__:
            return kungfu.Ok()
        except BaseException as e:
            return kungfu.Error(e)


__all__ = ("ResultNode",)
