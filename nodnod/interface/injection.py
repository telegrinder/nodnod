import typing_extensions as typing

from nodnod.utils.injection import get_injection_type as get_injection_arg_type
from nodnod.utils.is_type import is_type

_INJECTION: typing.Final = typing.Sentinel("_IS_INJECTION")
_AnnotatedAlias: type[typing.Any] = getattr(typing, "_AnnotatedAlias")


def is_injection(obj: typing.Any, /) -> bool:
    return is_type(obj, Injection) or (
        typing.get_origin(obj) is typing.Annotated and getattr(obj, "__metadata__") == (_INJECTION,)
    )


type Injection[T] = typing.Annotated[T, _INJECTION]


__all__ = ("Injection", "is_injection", "get_injection_arg_type")
