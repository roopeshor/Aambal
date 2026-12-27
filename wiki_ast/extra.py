from copy import deepcopy
from dataclasses import fields
from collections import defaultdict
from typing import Any

from wiki_ast.ast_node import *


def merge_dicts(
    d1: dict[type, list[Any]], 
    d2: dict[type, list[Any]]
) -> dict[type, list[Any]]:
    merged = defaultdict(list)
    for d in (d1, d2):
        for key, value in d.items():
            merged[key].extend(value)
    return dict(merged)

def list_nodes(nodes: list[Node]) -> dict[type, list[Node]]:
    """Returns dictionary of all available node types"""
    result: dict[type, list[Node]] = {
        Node: [],
        ContainerNode: [],
        SingletonNode: [],
        DocumentNode: [],
        TextNode: [],
        RawNode: [],
        TeXNode: [],
        LinkNode: [],
        WikiLinkNode: [],
        ExternalLinkNode: [],
        HTMLNode: [],
        ListNode: [],
        ListItemNode: [],
        ImageNode: [],
        LineBreakNode: [],
        TitleNode: [],
        SectionNode: [],
        CommentNode: [],
        FormatterNode: [],
        AlignNode: [],
        TableNode: [],
        TableRowNode: [],
        TableCellNode: [],
        TableHeaderCell: [],
        TableHeaderRow: [],
        TemplateNode: [],
        ParserFunctionNode: [],
        RunningHeaderNode: [],
        LcrNode: [],
        SICNode: [],
        HWSNode: [],
        HWENode: [],
        PageBreakNode: [],
        ContinueNode: [],
        TemplateArgument: []
    }
    for node in nodes:
        cls = node.__class__
        if result[cls]: result[cls].append(node)
        else: result[cls] = [node]
        
        if isinstance(node, ContainerNode):
            result = merge_dicts(result, list_nodes(node.nodes))
        
    return result

def substitute_nodes(
    nodes: list[Node],
    substitutions: dict[str, Any],
) -> list[Node]:
    """
    Substitute AST nodes using their IDs.

    Supports node replacement and Field-level replacement:
    ```
    substitutions = {
        "node_id1": TextNode(value="Replacement")
        "node_id2": {
            "target": "https://example.com/image.jpg",
            "caption": [TextNode(value="New caption")]
        }
    }
    ```
    The replacement node inherits the original node's ID.
    """

    def transform_value(value: Any) -> Any:
        """Recursively transform AST nodes inside containers."""

        if isinstance(value, Node):
            return substitute_node(value)

        if isinstance(value, list):
            return [transform_value(item) for item in value]

        if isinstance(value, tuple):
            return tuple(transform_value(item) for item in value)

        if isinstance(value, dict):
            return {
                key: transform_value(item)
                for key, item in value.items()
            }

        return value

    def visit_children(node: Node) -> None:
        """Apply substitutions recursively to all dataclass fields."""

        for field in fields(node):
            if field.name == "id":
                continue

            value = getattr(node, field.name)
            updated = transform_value(value)

            if updated is not value:
                setattr(node, field.name, updated)

    def substitute_node(node: Node) -> Node:
        node_id = node.id
        replacement = substitutions.get(node_id)

        if replacement is None:
            visit_children(node)
            return node

        # Complete node replacement.
        if isinstance(replacement, Node):
            new_node = deepcopy(replacement)

            # Preserve the original node's identity.
            new_node.id = node_id

            visit_children(new_node)
            return new_node

        # Field-level replacement.
        if isinstance(replacement, dict):
            for field_name, value in replacement.items():
                if field_name == "id":
                    raise ValueError(
                        "The node ID cannot be changed through substitution."
                    )

                if not hasattr(node, field_name):
                    raise AttributeError(
                        f"{type(node).__name__} has no field "
                        f"{field_name!r}"
                    )

                setattr(node, field_name, deepcopy(value))

            visit_children(node)
            return node

        raise TypeError(
            f"Invalid substitution for node {node_id!r}: "
            f"expected a Node or dict, got {type(replacement).__name__}"
        )

    return [substitute_node(node) for node in nodes]
