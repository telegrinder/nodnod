import threading

import kungfu
import typing_extensions as typing

from nodnod.builder.build_queue import build_queue
from nodnod.error import NodeBuildError, NodeError
from nodnod.node.adapter import adapt
from nodnod.utils.call import call_with_context
from nodnod.utils.compose_signature import ComposeSignature, resolve_compose_signature
from nodnod.utils.create_node import create_node_from_composable
from nodnod.utils.forward_references import (
    fill_forward_refs_requests,
    initialize_requested_nodes,
    register_node_as_initialized,
)
from nodnod.utils.injection import get_injection_type, is_injection
from nodnod.utils.is_composable import is_composable
from nodnod.utils.is_type import is_type
from nodnod.utils.misc import reverse_dict
from nodnod.value import Value

type NodeType[T = typing.Any] = type[Node[T]]
type Queue = list[type[Node]]
type InjectionHook = typing.Callable[[type[Node], str, typing.Any], kungfu.Pulse[str]]
type Generator[T = typing.Any] = typing.Generator[T, None, None] | typing.AsyncGenerator[T, None]
type Coroutine[T = typing.Any] = typing.Coroutine[typing.Any, typing.Any, T]
type ComposeResponse[T = typing.Any] = Generator[T] | Coroutine[T] | Node[T] | T

_Initialize = kungfu.F[set[Value]]

_UNDEFINED: typing.Final = typing.Sentinel("_UNDEFINED")
_NO_DEFAULT: typing.Final = typing.Sentinel("_NO_DEFAULT")
_NODE_LOCK: typing.Final = threading.RLock()


def _get_node_magic_attribute(
    node: NodeType,
    attribute_name: str,
    undefined_value: typing.Any = None,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> typing.Any:
    if (value := getattr(node, attribute_name, undefined_value)) is undefined_value:
        if default is _NO_DEFAULT:
            raise AttributeError(
                f"Node `{node.__name__}` has no dunder attribute `{attribute_name}`. "
                "Perhaps the node has not been built yet or is `abstract=True`?",
            )

        value = default

    return value


def get_node_type(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> typing.Any:
    return _get_node_magic_attribute(node, "__type__", _UNDEFINED, default=default)


def get_node_map(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> typing.Mapping[typing.Any, NodeType]:
    return _get_node_magic_attribute(node, "__map__", default=default)


def get_node_dependencies(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> set[NodeType]:
    return _get_node_magic_attribute(node, "__dependencies__", default=default)


def get_node_injections(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> set[typing.Any]:
    return _get_node_magic_attribute(node, "__injections__", default=default)


def get_node_compose_names_by_type(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> typing.MutableMapping[typing.Any, str]:
    return _get_node_magic_attribute(node, "__compose_names_by_type__", default=default)


def get_node_traverse(
    node: NodeType,
    /,
    *,
    default: typing.Any = _NO_DEFAULT,
) -> Queue:
    return _get_node_magic_attribute(node, "__traverse__", default=default)


def call_node_initialize[T](node: NodeType[T], values: set[Value], /) -> ComposeResponse[T]:
    return _get_node_magic_attribute(node, "__initialize__")(values)


class Node[T = typing.Any, Root = typing.Any]:
    __type__: typing.Any = _UNDEFINED
    __map__: typing.Mapping[typing.Any, NodeType] | None = None
    __dependencies__: set[NodeType] | None = None
    __injections__: set[typing.Any] | None = None
    __compose_names_by_type__: dict[typing.Any, str] | None = None
    __traverse__: Queue | None = None
    __initialize__: typing.Callable[[set[Value]], ComposeResponse[T]] | None = None

    def __repr__(self) -> str:
        return f"<node `{type(self).__name__}`>"

    def __init_subclass__(cls, abstract: bool = False, injection_hooks: tuple[InjectionHook, ...] = ()) -> None:
        if abstract is True:
            return

        with _NODE_LOCK:
            cls.__build(abstract=abstract, injection_hooks=injection_hooks)
            register_node_as_initialized(cls)
            initialize_requested_nodes(cls.__name__)

    @classmethod
    def __build(
        cls,
        *,
        abstract: bool,
        injection_hooks: tuple[InjectionHook, ...] = (),
    ) -> None:
        if cls.__initialize__ is not None:
            return

        compose_signature = resolve_compose_signature(cls)
        if fill_forward_refs_requests(
            cls,
            compose_signature.initial_annotations,
            abstract,
            injection_hooks,
        ):
            return

        cls.__build_map()
        cls.__build_dependencies(compose_signature, injection_hooks)
        cls.__build_initialize()

    @classmethod
    def __build_dependencies(
        cls,
        compose_signature: ComposeSignature,
        injection_hooks: tuple[InjectionHook, ...],
        /,
    ) -> None:
        dependencies: set[type[Node]] = set()
        injections: set[typing.Any] = set()
        compose_types_by_name: dict[str, typing.Any] = {}

        for name, (initial_annotation, resolved_annotation) in compose_signature.resolve_annotations(cls).items():
            compose_type = resolved_annotation

            match adapt(cls, initial_annotation, resolved_annotation):
                case kungfu.Some((dependency, compose_type)):
                    dependencies.add(dependency)
                case _:
                    if not cls.__check_injection_hooks(name, resolved_annotation, injection_hooks):
                        if isinstance(resolved_annotation, str | typing.ForwardRef):
                            raise NodeBuildError(
                                f"Unresolved dependency for `{name}` of `{cls.__name__}`, "
                                "it looks like a `ForwardRef` that could not be resolved.",
                            )

                        compose_type = (
                            get_injection_type(resolved_annotation, owner=cls.__compose__)
                            if is_injection(resolved_annotation)
                            else resolved_annotation
                        )
                        injections.add(compose_type)

            compose_types_by_name[name] = compose_type

        if cls.__dependencies__ is None:
            cls.__dependencies__ = dependencies

        if cls.__injections__ is None:
            cls.__injections__ = injections

        cls.__build_compose_names_by_type(compose_types_by_name)

    @classmethod
    def __build_compose_names_by_type(cls, compose_types_by_name: dict[str, typing.Any], /) -> None:
        if cls.__compose_names_by_type__ is not None:
            return

        externals: frozenset[str] = getattr(cls, "__externals__", frozenset())
        seen_types: dict[typing.Any, str] = {}

        for arg_name, arg_type in compose_types_by_name.items():
            if arg_name in externals:
                continue

            if arg_type in seen_types:
                raise NodeBuildError(
                    f"`{cls.__name__}.__compose__` has parameters `{seen_types[arg_type]}` "
                    f"and `{arg_name}` that resolve to the same dependency type "
                    f"`{getattr(arg_type, '__name__', arg_type)!r}`; a node cannot depend "
                    "on the same type under two parameter names.",
                )

            seen_types[arg_type] = arg_name

        cls.__compose_names_by_type__ = reverse_dict(compose_types_by_name)

    @classmethod
    def __build_map(cls) -> None:
        if cls.__map__ is None:
            cls.__map__ = {}
            return

        if cls.__map__:
            cls.__map__ = {
                dep: node if is_type(node, Node) else create_node_from_composable(node)
                for dep, node in cls.__map__.items()
                if is_composable(node)
            }

    @classmethod
    def __build_initialize(cls) -> None:
        if cls.__traverse__ is None:
            cls.__traverse__ = build_queue(cls, [])

        if cls.__type__ is _UNDEFINED:
            cls.__type__ = cls

        if cls.__initialize__ is None:
            cls.__initialize__ = (
                _Initialize().then(cls.__prepare_composition_context).then(cls.__call_compose_with_context)
            )

    @classmethod
    def __prepare_composition_context(cls, values: set[Value]) -> typing.Mapping[str, typing.Any]:
        compose_names_by_type = get_node_compose_names_by_type(cls)
        return {
            compose_names_by_type[value.cls]: value.value for value in values if value.cls in compose_names_by_type
        }

    @classmethod
    def __call_compose_with_context(cls, context: typing.Mapping[str, typing.Any]) -> ComposeResponse[T]:
        return (
            call_with_context(cls.__compose__, context)
            .map_err(lambda name: NodeError(f"Name `{name}` was not found."))
            .unwrap()
        )

    @classmethod
    def __check_injection_hooks(
        cls,
        name: str,
        annotation: typing.Any,
        injection_hooks: tuple[InjectionHook, ...],
        /,
    ) -> bool:
        for hook in injection_hooks:  # noqa: SIM110
            if hook(cls, name, annotation):
                return True

        return False

    @classmethod
    def __compose__(cls) -> ComposeResponse[T]:
        raise NotImplementedError(
            f"`{cls.__name__}` does not implements `__compose__`. Maybe it should be `abstract=True`?",
        )


__all__ = ("Node",)
