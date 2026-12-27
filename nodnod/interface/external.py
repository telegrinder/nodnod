import dataclasses
import typing


def _is_tuple_of_annotation_and_key(item: typing.Any, /) -> typing.TypeIs[tuple[typing.Any, ...]]:
    return not (
        not isinstance(item, tuple)
        or len((item := typing.cast("tuple[typing.Any, ...]", item))) < 2
        or not isinstance(item[1], str)
    )


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _External:
    key: str | None

    def __class_getitem__(cls, item: typing.Any, /) -> typing.Any:
        return cls(key=item[1] if _is_tuple_of_annotation_and_key(item) else None)


if typing.TYPE_CHECKING:
    from typing import Annotated as Extern

    type External[T] = T

else:
    Extern = External = _External


class Externals(dict[str, typing.Any]):
    pass


__all__ = ("Externals", "Extern", "External")
