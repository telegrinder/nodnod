import inspect
import types

import kungfu
import typing_extensions as typing

from nodnod.error import NodeError
from nodnod.node.node import (
    ComposeResponse,
    Node,
    call_node_initialize,
    get_node_dependencies,
    get_node_injections,
    get_node_type,
)
from nodnod.scope import Scope
from nodnod.utils.generator import generator_asend, generator_send
from nodnod.value import Value


async def initialize_node[T](cls: type[Node], value: ComposeResponse[T]) -> Value[T]:
    if inspect.isawaitable(value):
        value = await value

    if isinstance(value, types.GeneratorType):
        generator = typing.cast("typing.Generator[T, None, None]", value)
        value = generator_send(generator).expect("Generator did not generate any value")
        return Value(cls, value, generator=generator)

    if isinstance(value, types.AsyncGeneratorType):
        generator = typing.cast("typing.AsyncGenerator[T, None]", value)
        value = (await generator_asend(generator)).expect("Generator did not generate any value")
        return Value(cls, value, generator=generator)

    return Value(cls, typing.cast("T", value))


async def compose_node[T](
    node: type[Node[T]],
    node_scope: Scope,
    local_scope: Scope,
    winner: Value | None = None,
) -> kungfu.Result[Value[T], NodeError]:
    """Composes node into a boxed value.
    If node is already composed in scope, then returns box value from scope"""

    if n := node_scope.retrieve(node):
        return n.cast()

    try:
        if hasattr(node, "__either__"):
            dependencies = _either_dependencies(node, local_scope, winner)
        else:
            dependencies = _node_dependencies(node, local_scope)

        node_scope[node] = await initialize_node(
            cls=get_node_type(node),
            value=call_node_initialize(node, dependencies),
        )
    except NodeError as e:
        return kungfu.Error(NodeError(f"failed to compose `{node.__name__}`", from_error=e))

    return kungfu.Ok(node_scope[node])


def _either_dependencies(node: type[Node], local_scope: Scope, winner: Value | None) -> set[Value]:
    if winner is not None:
        return {winner}

    for candidate in getattr(node, "__either__"):
        if dep := local_scope.retrieve(candidate):
            return {dep.value}

    return set()


def _node_dependencies(node: type[Node], local_scope: Scope) -> set[Value]:
    dependencies: set[Value] = set()

    for dependency in get_node_dependencies(node):
        if dep := local_scope.retrieve(dependency):
            dependencies.add(dep.value)

    for injected_type in get_node_injections(node):
        dependencies.add(
            local_scope.retrieve(injected_type).expect(
                NodeError(f"couldn't inject `{typing.type_repr(injected_type)}` because it was not set"),
            ),
        )

    return dependencies


__all__ = ("compose_node", "initialize_node")
