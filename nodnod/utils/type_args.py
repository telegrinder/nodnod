import typing

import typing_extensions

from nodnod.error import NodeBuildError

type AnnotationForm = typing.Any
type TypeParameter = typing.Union[
    typing.TypeVar,
    typing.TypeVarTuple,
    typing.ParamSpec,
    typing_extensions.TypeVar,
    typing_extensions.TypeVarTuple,
    typing.ParamSpec,
]
type TypeParameters = tuple[TypeParameter, ...]

TypeVarTuple = typing.TypeVarTuple | typing_extensions.TypeVarTuple


def get_type_args_values(
    args: tuple[typing.Any, ...], parameters: TypeParameters
) -> dict[TypeParameter, typing.Any]:
    if not parameters:
        return {}

    type_args: dict[TypeParameter, typing.Any] = {}
    index = 0

    for i, parameter in enumerate(parameters):
        if isinstance(parameter, TypeVarTuple):
            count = max(len(args) - index - (len(parameters) - i - 1), 0)
            type_args[parameter] = tuple(args[index : index + count])
            index += count
        elif index < len(args):
            type_args[parameter] = args[index]
            index += 1
        elif parameter.has_default():
            type_args[parameter] = parameter.__default__
        else:
            parameters_count = len(parameters)
            raise NodeBuildError(
                f"Missing type argument for `{parameter.__name__}`: "
                f"expected at least {parameters_count} type argument{'s' if parameters_count > 1 else ''}"
                f", got {len(args)}.",
            )

    return type_args


__all__ = ("get_type_args_values",)
