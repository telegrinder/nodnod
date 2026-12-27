import inspect
from dataclasses import dataclass, field
from functools import wraps
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Unpack,
    cast,
    dataclass_transform,
    overload,
)

from nodnod.node.node import InjectionHook, Node
from nodnod.utils.create_node import create_node

if TYPE_CHECKING:
    from typing import NotRequired, TypedDict

    class _DataclassKwargs(TypedDict, total=False):
        init: NotRequired[bool]
        repr: NotRequired[bool]
        eq: NotRequired[bool]
        order: NotRequired[bool]
        unsafe_hash: NotRequired[bool]
        frozen: NotRequired[bool]
        match_args: NotRequired[bool]
        kw_only: NotRequired[bool]
        slots: NotRequired[bool]
        weakref_slot: NotRequired[bool]


@overload
@dataclass_transform(field_specifiers=(field,))
def node_pack[T](cls: type[T], /) -> type[T]: ...


@overload
@dataclass_transform(field_specifiers=(field,))
def node_pack[T](
    *,
    abstract: bool = ...,
    injection_hooks: tuple[InjectionHook, ...] = ...,
    **dataclass_kwargs: Unpack["_DataclassKwargs"],
) -> Callable[[type[T]], type[T]]: ...


def node_pack[T](
    cls: type[T] | None = None,
    /,
    *,
    abstract: bool = False,
    injection_hooks: tuple[InjectionHook, ...] = (),
    **dataclass_kwargs: Unpack["_DataclassKwargs"],
) -> type[T] | Callable[[type[T]], type[T]]:
    def decorator(cls_: type[T], /) -> type[T]:
        new_node = create_node(
            cls_.__name__,
            PackNode,
            (cls_,),
            dict(vars(cls_)),
            abstract=abstract,
            injection_hooks=injection_hooks,
            **dataclass_kwargs,
        )
        return cast("type[T]", new_node)

    return decorator if cls is None else decorator(cls)


@dataclass_transform(field_specifiers=(field,))
class PackNode(Node, abstract=True):
    def __init_subclass__(
        cls,
        abstract: bool = False,
        injection_hooks: tuple[InjectionHook, ...] = (),
        **dataclass_kwargs: Unpack["_DataclassKwargs"],
    ) -> None:
        dataclass(cls, **dataclass_kwargs)

        if not abstract:
            return

        @(lambda compose: setattr(cls, "__compose__", compose))
        @wraps(wrapped=cls.__init__, assigned=("__module__", "__doc__", "__annotate__", "__type_params__"))
        @(
            lambda compose: (
                setattr(compose, "__signature__", inspect.signature(cls).replace(return_annotation=cls)) or compose
            )
        )
        def __compose__(*args: Any, **kwargs: Any) -> Any:  # noqa: N807
            instance = object.__new__(cls)
            instance.__init__(*args, **kwargs)
            return instance

        super().__init_subclass__(
            abstract=abstract,
            injection_hooks=injection_hooks,
        )


__all__ = ("PackNode", "node_pack")
