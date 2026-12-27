import collections
import dataclasses
import typing
import warnings

if typing.TYPE_CHECKING:
    from nodnod.node.node import Node

type NodeType = type[Node]
type InitializeParameters = tuple[typing.Any, ...]

FORWARD_REF_REQUESTS: typing.Final[
    typing.MutableMapping[str, typing.MutableMapping[NodeType, InitializeParameters]]
] = collections.defaultdict(dict)
INITIALIZED_FORWARD_REFS: typing.Final[typing.MutableMapping[str, typing.Any]] = {}


def initialize_forward_refs(
    forward_refs: dict[str, typing.Any],
    *,
    is_from_function: bool = False,
    own_node: "type[Node] | None" = None,
) -> None:
    for type_name in tuple(FORWARD_REF_REQUESTS):
        requesters = FORWARD_REF_REQUESTS.get(type_name)
        if requesters is None:
            continue

        if type_name in forward_refs:
            FORWARD_REF_REQUESTS.pop(type_name)
            INITIALIZED_FORWARD_REFS[type_name] = forward_refs[type_name]

            for dependency in requesters:
                dependency.__init_subclass__()

            continue

        if not is_from_function:
            raise LookupError(f"Dependency `{type_name}` not found")

        if own_node is not None and own_node not in requesters:
            continue

        # The ref belongs to the function being built (likely a TYPE_CHECKING-only type taken as
        # an external). Mark it external; the owning function node is re-initialized (with its
        # injection hooks) by create_node_from_function. Remove only this function's own request,
        # preserving any foreign class co-requesters waiting on the same name.
        INITIALIZED_FORWARD_REFS.setdefault(type_name, ExternalDependency(name=type_name))

        if own_node is not None:
            requesters.pop(own_node)

        if own_node is None or not requesters:
            FORWARD_REF_REQUESTS.pop(type_name, None)


def fill_forward_refs_requests(
    node: NodeType,
    annotations: typing.MutableMapping[str, typing.Any],
    /,
    *initialize_args: typing.Any,
) -> bool:
    has_forward_refs_requests = False

    for name, annotation in annotations.items():
        if isinstance(annotation, typing.ForwardRef):
            forward_arg = annotation.__forward_arg__

            if (initialized_ref := INITIALIZED_FORWARD_REFS.get(forward_arg)) is not None:
                annotations[name] = initialized_ref
                continue

            if forward_arg == node.__name__:
                annotations[name] = node
                continue

            FORWARD_REF_REQUESTS[forward_arg][node] = initialize_args
            has_forward_refs_requests = True

    return has_forward_refs_requests


def register_node_as_initialized(node: NodeType, /) -> None:
    existing = INITIALIZED_FORWARD_REFS.get(node.__name__)
    if existing is not None and existing is not node and node.__name__ in FORWARD_REF_REQUESTS:
        warnings.warn(
            f"Two different Node classes are registered under the name `{node.__name__}`; "
            f"a string forward reference to `{node.__name__}` is ambiguous and may resolve "
            "to the wrong node. Import the type directly or rename to disambiguate.",
            RuntimeWarning,
            stacklevel=3,
        )

    INITIALIZED_FORWARD_REFS[node.__name__] = node


def initialize_requested_nodes(node_name: str, /) -> None:
    for request, init_params in FORWARD_REF_REQUESTS.pop(node_name, {}).items():
        request.__init_subclass__(*init_params)


@dataclasses.dataclass(frozen=True, slots=True, repr=False)
class ExternalDependency:
    name: str

    def __str__(self) -> str:
        return self.name

    def __hash__(self) -> int:
        return hash(self.name)


__all__ = ("ExternalDependency",)
