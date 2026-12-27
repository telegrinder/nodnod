import typing

from kungfu import Error, Ok

from nodnod.utils.is_composable import is_composable


def is_result_like(
    ann: typing.Any,
    result_like_types: frozenset[type[Ok[typing.Any]] | type[Error[typing.Any]]],
    /,
) -> bool:
    return (
        len(args := typing.get_args(ann)) == 2
        and (typing.get_origin(left := args[0]) or left) in result_like_types
        and (typing.get_origin(right := args[1]) or right) in result_like_types
        and len(generic_args := (typing.get_args(left) or typing.get_args(right))) == 1
        and is_composable(typing.get_origin(generic_arg := generic_args[0]) or generic_arg)
    )


__all__ = ("is_result_like",)
