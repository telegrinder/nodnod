import typing

from nodnod.interface.is_node import is_node
from nodnod.utils.create_node import create_base_node

if typing.TYPE_CHECKING:
    from nodnod.interface.composable import Composable

type Coroutine[T] = typing.Coroutine[typing.Any, typing.Any, T]
type Generator[T] = typing.Generator[T, typing.Any, typing.Any] | typing.AsyncGenerator[T, typing.Any]


def is_annotation_scalar(annotation: typing.Any, /) -> bool:
    return isinstance(annotation, _Scalar)


class _Scalar:
    annotation: typing.Any
    composable: "Composable"

    def __init__(self, annotation: typing.Any, composable: typing.Any) -> None:
        self.annotation = annotation
        self.composable = composable

    def __class_getitem__(cls, items: tuple[typing.Any, ...], /) -> typing.Self:
        if not isinstance(items, tuple) or len(items) != 2:
            raise TypeError(f"Expected 2 items (annotation and composable like), got `{items!r}`.")
        return cls(*items)


class scalar_node[T]:  # noqa: N801
    @typing.overload
    def __new__(cls, x: "Composable[Coroutine[T]]", /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: "Composable[Generator[T]]", /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: "Composable[T]", /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: typing.Callable[..., Coroutine[T]], /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: typing.Callable[..., Generator[T]], /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: typing.Callable[..., T], /) -> type[T]: ...

    @typing.overload
    def __new__(cls, x: T, /) -> type[T]: ...

    def __new__(cls, obj: typing.Any, /) -> typing.Any:
        if isinstance(obj, type):
            if not any(is_node(base) for base in obj.mro()):
                return create_base_node(
                    obj.__name__,
                    (obj,),
                    dict(is_scalar=True, __module__=obj.__module__),
                )

            obj.is_scalar = True
            return obj

        if callable(obj):
            return create_base_node(
                f"ScalarNode:{getattr(obj, '__name__', None) or type(obj).__name__}",
                (),
                dict(
                    __compose__=obj,
                    __module__=getattr(obj, "__module__", "<module>"),
                    is_scalar=True,
                ),
            )

        raise TypeError(f"scalar_node must be kind of class or function, got `{type(obj)}`.")


if typing.TYPE_CHECKING:
    from typing import Annotated as Scalar

else:
    Scalar = _Scalar


__all__ = ("Scalar", "scalar_node")
