from enum import Enum
from dataclasses import fields, is_dataclass
from .ast_node import Node, TextNode, DocumentNode
import json

"""suite of printers"""

def get_class_name(cls):
    return type(cls).__name__.replace("Node", "")


def ast_to_dict(value):
    """Recursively convert AST objects into JSON-compatible Python objects."""

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, set):
        return [
            ast_to_dict(item)
            for item in sorted(value, key=lambda x: getattr(x, "name", str(x)))
        ]

    if isinstance(value, (list, tuple)):
        return [ast_to_dict(item) for item in value]

    if isinstance(value, dict):
        return {
            str(key): ast_to_dict(item)
            for key, item in value.items()
        }

    if is_dataclass(value) and not isinstance(value, type):
        result = {
            "type": get_class_name(value)
        }
        for f in fields(value):
            field_value = getattr(value, f.name)

            # Skip empty optional fields and collections.
            if field_value is None or field_value == "":
                continue

            if isinstance(field_value, (list, tuple, set, dict)) and not field_value:
                continue
            result[f.name] = ast_to_dict(field_value)

        return result

    return repr(value)

def dart_repr(value, indent=0, step=2):
    """
    Convert an AST into a Dart-style constructor string.

    Eg:
        DocumentNode(
          children: [
            TextNode(value: "Hello"),
          ],
        )
    """

    prefix = " " * indent
    inner_indent = indent + step
    inner_prefix = " " * inner_indent

    if value is None:
        return "null"

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)

    if isinstance(value, (int, float)):
        return str(value)

    if isinstance(value, list):
        if not value:
            return "[]"

        items = [
            inner_prefix + dart_repr(item, inner_indent, step)
            for item in value
        ]

        return "[\n" + ",\n".join(items) + ",\n" + prefix + "]"

    if isinstance(value, dict):
        if not value:
            return "{}"

        items = [
            inner_prefix
            + dart_repr(key, inner_indent, step)
            + ": "
            + dart_repr(item, inner_indent, step)
            for key, item in value.items()
        ]

        return "{\n" + ",\n".join(items) + ",\n" + prefix + "}"
    if isinstance(value, Enum):
        return f"{get_class_name(value)}.{value.name}"

    if isinstance(value, set):
        if not value:
            return "set()"

        items = sorted(value, key=lambda item: item.name)

        parts: list[str] = [
            dart_repr(item, indent, step)
            for item in items
        ]

        return "{" + ", ".join(parts) + "}"


    if isinstance(value, Node):
        items = []

        for f in fields(value):
            if f.name == "font_size" and isinstance(value, TextNode) and value.font_size == 1.0:
                continue

            field_value = getattr(value, f.name)

            # Skip fields with no meaningful value.
            if field_value is None or field_value == "":
                continue

            if isinstance(field_value, (list, tuple, set, dict)) and not field_value:
                continue

            items.append(
                f"{f.name}: {dart_repr(field_value, indent + step, step)}"
            )

        if not items:
            return f"{get_class_name(value)}()"

        # Keep simple nodes on a single line.
        if all(
            not isinstance(getattr(value, f.name), (list, tuple, dict))
            and not (
                isinstance(getattr(value, f.name), (set, frozenset))
                and getattr(value, f.name)
            )
            for f in fields(value)
            if getattr(value, f.name) is not None
            and getattr(value, f.name) != ""
        ):
            return f"{get_class_name(value)}({', '.join(items)})"

        pad = " " * (indent + step)
        closing_pad = " " * indent

        return (
            f"{get_class_name(value)}(\n"
            + ",\n".join(pad + item for item in items)
            + f"\n{closing_pad})"
        )


    return repr(value)

def json_repr(value: DocumentNode, indent=2):
    """Return a formatted JSON representation of an AST."""
    return json.dumps(
        ast_to_dict(value),
        ensure_ascii=False,
        indent=indent
    )

def ast_repr(value, indent=0, step=2):
    """
    Print AST objects in a custom brace-based format.

    Example:
        Document {
          Section {
            level: 1,
            Text {
              "Hello",
              styles: [TextStyle.BOLD]
            }
          }
        }
    """

    outer_prefix = " " * indent
    inner_indent = indent + step
    inner_prefix = " " * inner_indent

    # Primitive values
    if value is None:
        return "null"

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)

    if isinstance(value, (int, float)):
        return str(value)

    # Enum
    if isinstance(value, Enum):
        return f"{get_class_name(value)}.{value.name}"

    # Lists and tuples
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"

        items = [
            ast_repr(item, inner_indent, step)
            for item in value
        ]
        unlined = "[" + ", ".join(items) + "]"
        return unlined if len(unlined) < 50 else "[\n" + f",\n{inner_prefix}".join(items) + ",\n" + outer_prefix + "]"

    # Sets
    if isinstance(value, (set, frozenset)):
        if not value:
            return "[]"

        items = sorted(value, key=lambda x: getattr(x, "name", str(x)))

        return ast_repr(list(items), indent, step)

    # Dictionaries
    if isinstance(value, dict):
        if not value:
            return "{}"

        items = [
            inner_prefix
            + ast_repr(key, inner_indent, step)
            + ": "
            + ast_repr(item, inner_indent, step)
            for key, item in value.items()
        ]

        return "{\n" + ",\n".join(items) + ",\n" + outer_prefix + "}"

    # AST nodes
    if isinstance(value, Node):
        items = []
        nodes_str = []
        for f in fields(value):
            field_value = getattr(value, f.name)

            # Skip default font size.
            if f.name == "nodes":
                nodes_str = [
                    ast_repr(child, inner_indent, step)
                    for child in field_value
                ]
                continue
            if f.name == "caption":
                items.extend([
                    ast_repr(child, inner_indent, step)
                    for child in field_value
                ])
                continue
            if (
                f.name == "font_size"
                and isinstance(value, TextNode)
                and field_value == 1.0
            ):
                continue

            # Skip empty fields.
            if field_value is None or field_value == "":
                continue

            if isinstance(field_value, (list, tuple, set, dict)) and not field_value:
                continue

            # TextNode.value is printed as an unnamed positional value.
            if isinstance(value, TextNode) and f.name == "value":
                items.append(
                    ast_repr(field_value, inner_indent, step)
                )
                continue

            rendered = ast_repr(field_value, inner_indent, step)

            items.append(f"{f.name}: {rendered}")
        items.extend(nodes_str)

        if not items:
            return f"{get_class_name(value)} {{}}"

        # Keep simple nodes on one line.
        if all(
            not isinstance(getattr(value, f.name), (list, tuple, dict, Node))
            and not (
                isinstance(getattr(value, f.name), (set, frozenset))
                and getattr(value, f.name)
            )
            for f in fields(value)
            if getattr(value, f.name) is not None
            and getattr(value, f.name) != ""
        ):
            return (
                f"{get_class_name(value)} "
                + "{ "
                + ", ".join(items)
                + " }"
            )

        return (
            f"{get_class_name(value)} {{\n"
            + ",\n".join(inner_prefix + item for item in items)
            + ",\n"
            + outer_prefix
            + "}"
        )

    return repr(value)
