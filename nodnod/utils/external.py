import typing


def is_external(obj: typing.Any, /) -> bool:
    from nodnod.interface.external import _External

    return isinstance(obj, _External)


__all__ = ("is_external",)
