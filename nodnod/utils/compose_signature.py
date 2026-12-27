import inspect
import sys
from typing import TypeAliasType

import typing_extensions as typing

from nodnod.error import NodeBuildError
from nodnod.utils.injection import is_injection
from nodnod.utils.resolve_signature import Signature, resolve_signature

if typing.TYPE_CHECKING:
    from nodnod.node.node import Node

type Annotation = typing.Any
type InitialAnnotation = typing.Any
type ResolvedAnnotation = typing.Any
type NodeType = type[Node]


def _convert_string_to_forward_ref(owner: NodeType, s: str, /) -> typing.ForwardRef:
    return typing.ForwardRef(
        s,
        module=sys.modules.get(getattr(owner.__compose__, "__module__", owner.__module__)),
    )


def _resolve_annotation(node: "type[Node]", annotation: typing.Any, /) -> typing.Any:
    from nodnod.interface.scalar import is_annotation_scalar

    initial_annotation = annotation

    while True:
        if type(annotation) is str:
            annotation = _convert_string_to_forward_ref(node, annotation)

        if isinstance(annotation, typing.ForwardRef):
            try:
                return typing.evaluate_forward_ref(
                    annotation,
                    owner=node.__compose__,
                    format=typing.Format.VALUE,
                )
            except NameError:
                return initial_annotation

        if is_annotation_scalar(annotation):
            annotation = annotation.composable

        if is_injection(annotation):
            return annotation

        origin_annotation = typing.get_origin(annotation) or annotation

        if isinstance(origin_annotation, TypeAliasType):
            annotation = origin_annotation.__value__
            continue

        if origin_annotation is typing.Annotated and getattr(annotation, "__metadata__", ()):
            annotation = annotation.__metadata__[0]
            continue

        return annotation


def resolve_compose_signature(node: "type[Node]", /) -> "ComposeSignature":
    bound_class = node.__compose__.__self__ if hasattr(node.__compose__, "__self__") else node
    resolved_signature = resolve_signature(
        node.__compose__,
        bound_class=type(bound_class) if not isinstance(bound_class, type) else bound_class,
        ignore_bound_parameters=True,
    )

    for var_param in (resolved_signature.var_positional, resolved_signature.var_keyword):
        if var_param is not None and var_param.annotation not in (typing.Any, inspect.Parameter.empty):
            raise NodeBuildError(
                f"`{node.__name__}.__compose__` annotates `{var_param.name}` "
                f"(`*args` / `**kwargs`), which cannot be wired as a dependency. "
                "Declare each dependency as an explicit parameter.",
            )

    return ComposeSignature(resolved_signature)


class ComposeSignature:
    def __init__(self, resolved_signature: Signature) -> None:
        self._resolved_signature = resolved_signature
        self.initial_annotations = resolved_signature.merge()

    def resolve_annotations(self, node: NodeType, /) -> dict[str, tuple[InitialAnnotation, ResolvedAnnotation]]:
        dependencies_map = typing.cast(
            "typing.Mapping[typing.Any, type[Node]]",
            node.__map__ or {},
        )
        annotations: dict[str, tuple[InitialAnnotation, ResolvedAnnotation]] = {}

        for name, initial_annotation in self.initial_annotations.items():
            if initial_annotation in dependencies_map:
                resolved_annotation = dependencies_map[initial_annotation]
            else:
                resolved_annotation = _resolve_annotation(node, initial_annotation)

            annotations[name] = (initial_annotation, resolved_annotation)

        return annotations


__all__ = ("resolve_compose_signature",)
