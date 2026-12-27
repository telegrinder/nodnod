import types
import typing

from kungfu.library.monad.option import NOTHING, Option, Some

from nodnod.utils.create_node import create_node_from_composable
from nodnod.utils.is_composable import is_composable
from nodnod.utils.is_type import is_type

if typing.TYPE_CHECKING:
    from nodnod.node.node import Node

type ComposeType = typing.Any
type NodeType = type[Node]
type Predicate = typing.Callable[[typing.Any, typing.Any], bool]
type Converter = typing.Callable[[NodeType, typing.Any, typing.Any], tuple[NodeType, ComposeType]]

_ADAPTERS: typing.Final[tuple[tuple[Predicate, Converter], ...]] = ()


def _lazy_load_adapters() -> None:
    from nodnod.interface.create_result_node import create_result_node, is_result
    from nodnod.interface.is_node import is_node
    from nodnod.interface.option_node import create_option_node, is_option
    from nodnod.interface.union_node import create_union_node, is_union

    global _ADAPTERS

    _ADAPTERS = (  # type: ignore
        (lambda _, res_ann: is_node(res_ann), lambda _, __, res_ann: (res_ann, res_ann)),
        (
            lambda _, res_ann: is_composable(res_ann),
            lambda _, __, res_ann: (create_node_from_composable(res_ann), res_ann),
        ),
        (
            lambda init_ann, _: is_option(init_ann),
            lambda _, init_ann, __: (create_option_node(init_ann), init_ann),
        ),
        (
            lambda init_ann, _: is_result(init_ann),
            lambda _, init_ann, __: (create_result_node(init_ann), init_ann),
        ),
        (lambda init_ann, _: is_union(init_ann), lambda _, init_ann, __: (create_union_node(init_ann), init_ann)),
        (_is_supported_generic_alias, _adapt_generic_alias),
    )


def _is_supported_generic_alias(_initial_annotation: typing.Any, resolved_annotation: typing.Any, /) -> bool:
    if not is_type(resolved_annotation, (type, tuple)) or not (args := typing.get_args(resolved_annotation)):
        return False

    first, *_ = args

    if is_type(resolved_annotation, type) and is_type(type(first), typing.TypeVar):
        return True

    return bool(
        is_type(resolved_annotation, tuple)
        and (
            typing.get_origin(first) is typing.Unpack
            and len(unpack_args := typing.get_args(first)) == 1
            and is_type(type(unpack_args[0]), typing.TypeVarTuple)
        )
    )


def _adapt_generic_alias(
    node_cls: NodeType,
    _annotation: types.GenericAlias,
    normalized_annotation: typing.Any,
    /,
) -> tuple[NodeType, ComposeType]:
    from nodnod.interface.generic import create_type_arg_node

    first, *_ = typing.get_args(normalized_annotation)
    node = create_type_arg_node(
        generic_node=node_cls,
        type_arg=first if is_type(type(first), typing.TypeVar) else typing.get_args(first)[0],
        node_type=normalized_annotation,
    )
    return node, normalized_annotation


def adapt(
    node_cls: NodeType, initial_annotation: typing.Any, resolved_annotation: typing.Any, /
) -> Option[tuple[NodeType, ComposeType]]:
    global _ADAPTERS

    if not _ADAPTERS:
        _lazy_load_adapters()

    for predicate, adapter in _ADAPTERS:
        if predicate(initial_annotation, resolved_annotation):
            return Some(adapter(node_cls, initial_annotation, resolved_annotation))

    return NOTHING


__all__ = ("adapt",)
