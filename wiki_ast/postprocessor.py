from copy import deepcopy
from typing import cast
from wiki_ast.ast_node import *
from wiki_ast.parser import parse_inline, _get_wiki_image_link
import re

# Template aliases
TEMPLATE_ALIASES = {
    "c": "c",
    "ന": "c",
    "center": "c",
    "rh": "rh",
    "runningheader": "rh",
    "lcr": "lcr",
    "sic": "sic",
    "hws": "hw",
    "hwe": "hw",
    "pic": "pic",
    "wikipagebreak": "pagebreak",
    "continue": "continue",
    "heading": "heading",
}

FONT_SCALAR_TAGS = {
    "big": 1.2,
    "small": .8
}

PAGE_CNT = 0

def get_cls(cls):
    return type(cls).__name__.replace("Node", "")

def _get_positional_argument(template: TemplateNode, index: int) -> list[Node]:
    positional = [
        arg for arg in template.nodes
        if arg.positional
    ]
    if index >= len(positional):
        return []
    return positional[index].nodes or []

def _get_named_argument(template: TemplateNode, name) -> list[Node]:
    name = name.casefold()
    for argument in reversed(template.nodes):
        if (
            not argument.positional
            and argument.name.strip().casefold() == name
        ):
            return argument.nodes
    return []

def _get_template_slot(template: TemplateNode, name, index) -> list[Node]:
    """
    Prefer named arguments, otherwise use positional arguments.
    """
    named = _get_named_argument(template, name)
    if named:
        return named
    return _get_positional_argument(template, index)

def _get_positional_non_node_arg(template: TemplateNode, idx: int) -> str:
    if idx >= len(template.nodes): return ""
    if isinstance(template.nodes[idx], TemplateArgument):
        return str(template.nodes[idx].value)
    else:
        return ""


def _make_rh(template: TemplateNode):
    positional = [
        arg.nodes
        for arg in template.nodes
        if arg.positional
    ]
    left = _get_named_argument(template, "left")
    center = _get_named_argument(template, "center")
    right = _get_named_argument(template, "right")

    if len(left) == 0:
        left: list[Node] = positional[0] if len(positional) > 0 else [TextNode(value="")]
    if len(center) == 0:
        center: list[Node] = positional[1] if len(positional) > 1 else [TextNode(value="")]
    if len(right) == 0:
        right: list[Node] = positional[2] if len(positional) > 2 else [TextNode(value="")]
    
    return RunningHeaderNode(
        left=left,
        center=center,
        right=right,
    )

def _make_lcr(template: TemplateNode):
    return LcrNode(
        left=_get_template_slot(template, "left", 0),
        center=_get_template_slot(template, "center", 1),
        right=_get_template_slot(template, "right", 2)
    )

def _make_center(template: TemplateNode):
    nodes = _get_positional_argument(template, 0)
    return AlignNode(align="center", nodes=nodes)

def _make_sic(template: TemplateNode):
    return SICNode(
        wrong=_get_positional_argument(template, 0),
        right=_get_positional_argument(template, 1)
    )

def _make_fig(template: TemplateNode):
    target = _get_positional_non_node_arg(template, 0)
    display_caption = parse_inline(_get_positional_non_node_arg(template, 1))
    semantic_caption = parse_inline(_get_positional_non_node_arg(template, 2)) or deepcopy(display_caption)
    fig_align = _get_positional_non_node_arg(template, 3) or "center"
    cap_pos = _get_positional_non_node_arg(template, 4) or "bottom"
    width = _get_positional_non_node_arg(template, 5)
    filename = _get_wiki_image_link(target.strip()) or ""
    return ImageNode(
        target=filename,
        caption=semantic_caption,
        attrs={
            "ws_caption":display_caption,
            "fig_align": fig_align,
            "cap_pos": cap_pos,
            "width": width,
        }
    )

def _make_hyph_word(template: TemplateNode) -> HWSNode|HWENode:
    a1 = _get_template_slot(template, "s", 0)
    a2 = _get_template_slot(template, "e", 1)
    if not isinstance(a1[0], TextNode):
        print(f"hyph word is not text: {a1}")
        a1 = TextNode(str(a1[0]))
    else: a1 = a1[0]

    if not isinstance(a2[0], TextNode):
        print(f"hyph word is not text: {a2}")
        a2 = TextNode(str(a2[0]))
    else: a2 = a2[0]

    if template.name == "hwe": return HWENode(end=a1, full=a2)
    else: return HWSNode(start=a1, full=a2)

def _make_pagebreak() -> PageBreakNode:
    global PAGE_CNT
    PAGE_CNT += 1
    return PageBreakNode(page=PAGE_CNT)

def _make_heading(template: TemplateNode) -> TitleNode:
    align = _get_positional_non_node_arg(template, 3)
    numbered = _get_positional_non_node_arg(template, 4) or "numbered"
    nodes = _get_positional_argument(template, 0)
    if align != "":
        nodes: list[Node] = [AlignNode(
            nodes=nodes,
            align=align
        )]
    return TitleNode(
        nodes=nodes,
        numbered=numbered != "unnumbered",
        level=int(_get_positional_non_node_arg(template, 1)),
    )

def _make_continue(N: TemplateNode) -> ContinueNode | TemplateNode:
    if N.nodes[0].value == "ol" or N.nodes[0].value == "ul":
        level = int(N.nodes[1].value) if len(N.nodes) > 1 else 1
        item = Cntn.OL if N.nodes[0].value == "ol" else Cntn.UL
        return ContinueNode(
            item=item,
            args={
                "level": level
            }
        )
    elif N.nodes[0].value == "table":
        return ContinueNode(item=Cntn.Table)
    return N

def _hierarchize_nodes(nodes: list[Node]) -> list[Node]:
    """
    Organize SectionNode objects hierarchically.
    Subsequent nodes become children of the most recent
    section whose level is lower than their own.
    """
    result = []
    stack = []
    for node in nodes:
        if isinstance(node, TitleNode):
            N = SectionNode(
                title=node,
                level=node.level
            )
            while stack and stack[-1].level >= node.level:
                stack.pop()
            if stack:
                stack[-1].nodes.append(N)
            else:
                result.append(N)
            stack.append(N)
        else:
            if stack:
                stack[-1].nodes.append(node)
            else:
                result.append(node)
            # Recursively organize nested containers.
            if isinstance(node, ContainerNode):
                node.nodes = _hierarchize_nodes(node.nodes)
    return result

def _remove_empty_text(nodes: list[Node]) -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, TextNode) and node.value == "": continue
        elif isinstance(node, ContainerNode):
            node.nodes = _remove_empty_text(node.nodes)
        result.append(node)
    return result

def _eval_sic(nodes: list[Node]) -> list[Node]:
    result = []
    for node in nodes:
        N = node
        if isinstance(node, SICNode):
            N = node.right
            if len(N) == 0:
                # idk who's gonna write this template
                continue
            if len(N) == 1:
                N = N[0]
        
        result.append(N)
    return result

def _remove_tags(nodes: list[Node], rm_tags: list[str]) -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, HTMLNode) and node.tag in rm_tags: continue
        elif isinstance(node, ContainerNode):
            node.nodes = _remove_tags(node.nodes, rm_tags)
        result.append(node)
    return result

def _remove_templates(nodes: list[Node], rm_temps: list[type]) -> list[Node]:
    result = []
    for node in nodes:
        if node.__class__ in rm_temps: continue
        elif isinstance(node, ContainerNode):
            node.nodes = _remove_templates(node.nodes, rm_temps)
        result.append(node)
    return result

def _replace_templates(nodes: list[Node], replacements: list[type], replacement: Node) -> list[Node]:
    result = []
    for node in nodes:
        if node.__class__ in replacements:
            node = replacement
        elif isinstance(node, ContainerNode):
            node.nodes = _replace_templates(node.nodes, replacements, replacement)
        result.append(node)
    return result

def prefix_imgsrc(nodes: list[Node], prefix="") -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, ImageNode):
            if node.target:
                node.target = f"{prefix}{node.target}"
        elif isinstance(node, ContainerNode):
            node.nodes = prefix_imgsrc(node.nodes, prefix=prefix)
        result.append(node)
    return result

def _rm_ws_around_hw(nodes: list[Node]) -> list[Node]:
    i = 0
    result = []
    while (i < len(nodes)):
        N = nodes[i]
        i += 1
        if isinstance(N, TextNode) and N.value.strip() == "":
            if result and isinstance(result[-1], HWSNode):
                continue
            if i < len(nodes) and isinstance(nodes[i], HWENode):
                continue
        if isinstance(N, ContainerNode):
            N.nodes = _rm_ws_around_hw(N.nodes)
        result.append(N)
    return result

def _join_hw(nodes: list[Node]) -> list[Node]:
    """Joins hwe and hws to previous text node"""
    result = []
    last_hws_i = -1
    i = 0
    while (i < len(nodes)):
        N = nodes[i]
        i += 1
        if isinstance(N, HWSNode):
            N = N.full
            last_hws_i = i-1
        elif isinstance(N, TextNode):
            if N.value.strip() != "":
                # something is wrong
                last_hws_i = -1
        elif isinstance(N, HWENode):
            N = N.full
            if last_hws_i >= 0:
                prev = nodes[last_hws_i]
                # matching full value
                if isinstance(prev, HWSNode) and N.value == prev.full.value:
                    last_hws_i = -1
                    continue
        elif isinstance(N, ContainerNode):
            last_hws_i = -1
            N.nodes = _join_hw(N.nodes)
        result.append(N)
    return result

def _substitute_templates(nodes: list[Node]) -> list[Node]:
    result = []
    for node in nodes:
        N = node
        if isinstance(N, TemplateNode):
            template_type = TEMPLATE_ALIASES.get(N.name)
            if template_type == "c": N = _make_center(N)
            elif template_type == "rh": N = _make_rh(N)
            elif template_type == "lcr": N = _make_lcr(N)
            elif template_type == "sic": N = _make_sic(N)
            elif template_type == "hw": N = _make_hyph_word(N)
            elif template_type == "pic": N = _make_fig(N)
            elif template_type == "pagebreak": N = _make_pagebreak()
            elif template_type == "heading":
                result.append(TextNode(value="\n\n")) # minor fix to make heads appear in next line
                N = _make_heading(N)
            elif template_type == "continue": N = _make_continue(N)
        elif isinstance(N, ContainerNode):
            N.nodes = _substitute_templates(N.nodes)
        result.append(N)
    return result

def _fold_font_sizes(nodes: list[Node], font_scale=1.0) -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, TextNode):
            node.font_size *= font_scale
        elif isinstance(node, HTMLNode):
            tag = node.tag.casefold()
            if tag in FONT_SCALAR_TAGS:
                result.extend(_fold_font_sizes(node.nodes, font_scale * FONT_SCALAR_TAGS[tag]))
                continue
        elif isinstance(node, ContainerNode):
            node.nodes = _fold_font_sizes(node.nodes, font_scale)
        result.append(node)
    return result

def _remove_ws_from_title(nodes: list[Node]) -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, TitleNode):
            for n in node.nodes:
                if isinstance(n, TextNode):
                    n.value = n.value.strip()
                    break
                # stop looking if next isnt text or comment
                elif not isinstance(n, CommentNode):
                    break
        result.append(node)
    return result

def _merge_adjacent_textnode(nodes: list[Node]) -> list[Node]:
    """Merge adjacent text nodes in given node list
    if they share same formatting and font"""

    result = []
    for node in nodes:
        if isinstance(node, ContainerNode):
            node.nodes = _merge_adjacent_textnode(node.nodes)
            if isinstance(node, SectionNode):
                node.title.nodes= _merge_adjacent_textnode(node.title.nodes)

            result.append(node)
            continue
        if ((not isinstance(node, TextNode))
            or (not result)
            or (not isinstance(result[-1], TextNode))
        ):
            # other singleton nodes
            result.append(node)
            continue

        previous = result[-1]

        is_same_format = (
            previous.styles == node.styles
            and previous.font_size == node.font_size
        )

        if is_same_format:
            previous.value += node.value
        elif not node.value.strip():
            # Whitespace-only node: append to previous text.
            previous.value += node.value
        elif not previous.value.strip():
            # Previous node is whitespace-only: prepend to current text.
            node.value = previous.value + node.value
            result[-1] = node
        else:
            result.append(node)
    return result

def _split_double_lb(nodes: list[Node]) -> list[Node]:
    """Splits text nodes containing more than 1 newline characters"""

    result = []
    for node in nodes:
        if isinstance(node, ContainerNode):
            node.nodes = _split_double_lb(node.nodes)
            if isinstance(node, SectionNode):
                node.title.nodes = _split_double_lb(node.title.nodes)
        elif isinstance(node, TextNode):
            splits = node.value.split("\n\n")
            l = len(splits)
            print(splits)
            if l == 1:
                node.value = splits[0].strip("\n")
            else:
                i = 0
                while i < l-1:
                    s = splits[i].strip("\n")
                    if s:
                        result.append(TextNode(value=f"{s}\n\n"))
                    i += 1
                result.append(TextNode(value=f"{splits[i].strip("\n")}"))
                continue
        result.append(node)
    return result

def _lift_titles_from_align(nodes: list[Node]) -> list[Node]:
    """Pull Title from align and container tags
    
    ie: from:
    ```
    Align {
        align: "center",
        Title {
            level: 1,
            Text { "H1" },
        },
    }
    ```

    to

    ```
    Title {
        level: 1,
        Align {
            align: "center",
            Text { "H1" },
        },
    }
    ```
    """
    result = []
    for node in nodes:
        N = node
        if isinstance(N, AlignNode):
            N.nodes = _lift_titles_from_align(N.nodes)
            sections = [
                child for child in N.nodes
                if isinstance(child, TitleNode)
            ]

            # Promote an aligned section to the parent level.
            if len(sections) == 1:
                section = sections[0]
                aligned_title = AlignNode(
                    align=N.align,
                    nodes=section.nodes
                )

                result.append(
                    TitleNode(
                        nodes=[aligned_title],
                        level=section.level,
                    )
                )
                continue

        elif isinstance(N, ContainerNode):
            N.nodes = _lift_titles_from_align(N.nodes)
        result.append(N)

    return result

def _is_whitespace(node):
    return isinstance(node, TextNode) and not node.value.strip()

def _list_matches_continue(list_node: ListNode, continue_node: ContinueNode):
    """Check whether a list matches a Continue marker."""
    item_type = continue_node.item

    if item_type == Cntn.OL:
        return list_node.ordered is True
    if item_type == Cntn.UL:
        return list_node.ordered is False

    return False

def _find_previous_list(
    nodes: list[Node],
    continue_node: ContinueNode,
) -> int | None:
    for index in range(len(nodes) - 1, -1, -1):
        node = nodes[index]

        if isinstance(node, ListNode):
            return (
                index
                if _list_matches_continue(node, continue_node)
                else None
            )

        if isinstance(node, (SectionNode, TitleNode)):
            return None

        if isinstance(node, PageBreakNode) or _is_whitespace(node):
            continue

        return None

    return None

def _continue_lists(nodes: list[Node]) -> list[Node]:
    """
    Merge fragmented lists across page breaks.

    A ContinueNode identifies the type of list being continued.
    Intervening inline nodes are moved into the previous list's
    last item. Structural nodes terminate the continuation.
    """

    result: list[Node] = []

    active_list: ListNode | None = None
    active_item: ListItemNode | None = None
    active_list_continue: ContinueNode | None = None

    for node in nodes:
        if active_list is not None:
            if isinstance(node, SectionNode):
                # A new section terminates list continuation.
                active_list = None
                active_item = None
                active_list_continue = None

            elif isinstance(node, ListNode):
                if (
                    active_list_continue is not None
                    and _list_matches_continue(node, active_list_continue)
                ):
                    active_list.nodes.extend(node.nodes)
                    active_list = None
                    active_item = None
                    active_list_continue = None
                    continue

                active_list = None
                active_item = None
                active_list_continue = None

            elif isinstance(node, ContinueNode):
                if _list_matches_continue(active_list, node):
                    active_list_continue = node
                    continue

            else:
                if active_item is not None:
                    active_item.nodes.append(node)
                    continue
        if isinstance(node, ContinueNode):
            list_index = _find_previous_list(result, node)

            if list_index is not None:
                candidate = result[list_index]

                if not isinstance(candidate, ListNode):
                    result.append(node)
                    continue

                if not candidate.nodes or not isinstance(
                    candidate.nodes[-1], ListItemNode
                ):
                    result.append(node)
                    continue

                active_list = candidate
                active_list_continue = node
                active_item = candidate.nodes[-1]

                trailing_nodes = result[list_index + 1:]
                del result[list_index + 1:]

                active_item.nodes.extend(trailing_nodes)
                continue

        result.append(node)

    return result

def _continue_tables(nodes: list[Node]) -> list[Node]:
    """
    Merge fragmented tables across page breaks.

    A ContinueNode(item="table") identifies a table continuation.
    The rows of the next table are appended to the previous table.

    PageBreakNodes between the two tables are inserted into the
    last cell of the previous table's last row.
    """
    result: list[Node] = []
    i = 0
    while i < len(nodes):
        node = nodes[i]
        if isinstance(node, ContainerNode) and not isinstance(node, (TableNode, TableRowNode)):
            node.nodes = _continue_tables(node.nodes)
        if isinstance(node, ContinueNode) and node.item == "table":
            # Find the previous table in the result.
            table_index = len(result) - 1
            while table_index >= 0:
                candidate = result[table_index]

                if isinstance(candidate, TableNode): break
                if isinstance(candidate, PageBreakNode) or (
                    isinstance(candidate, TextNode)
                    and not candidate.value.strip()
                ):
                    table_index -= 1
                    continue
                break
            if table_index < 0 or not isinstance(
                result[table_index], TableNode
            ):
                result.append(node)
                i += 1
                continue

            previous_table = cast(TableNode, result[table_index])
            # Collect nodes between the previous table and Continue.
            preceding_breaks: list[PageBreakNode] = []
            valid = True

            for intervening in result[table_index + 1:]:
                if isinstance(intervening, PageBreakNode):
                    preceding_breaks.append(intervening)
                elif isinstance(intervening, TextNode):
                    if intervening.value.strip():
                        valid = False
                        break
                else:
                    valid = False
                    break

            if not valid:
                result.append(node)
                i += 1
                continue

            # Find the next table, allowing whitespace and page breaks.
            following_breaks: list[PageBreakNode] = []
            next_table_index = i + 1

            while next_table_index < len(nodes):
                candidate = nodes[next_table_index]
                if isinstance(candidate, TableNode): break
                if isinstance(candidate, PageBreakNode):
                    following_breaks.append(candidate)
                elif isinstance(candidate, TextNode):
                    if candidate.value.strip(): break
                else: break
                next_table_index += 1
            if (
                next_table_index >= len(nodes)
                or not isinstance(nodes[next_table_index], TableNode)
            ):
                result.append(node)
                i += 1
                continue

            next_table = cast(TableNode, nodes[next_table_index])

            # Validate the previous table's last row and cell.
            if not previous_table.nodes or not isinstance(
                previous_table.nodes[-1], TableRowNode
            ):
                result.append(node)
                i += 1
                continue

            last_row = previous_table.nodes[-1]

            if not last_row.nodes or not isinstance(
                last_row.nodes[-1], TableCellNode
            ):
                result.append(node)
                i += 1
                continue

            # Insert page breaks into the previous table's last cell.
            last_cell = last_row.nodes[-1]
            last_cell.nodes.extend(preceding_breaks + following_breaks)

            # Merge the rows of the continued table.
            previous_table.nodes.extend(next_table.nodes)

            # Remove whitespace and page breaks after the previous table.
            del result[table_index + 1:]

            # Skip ContinueNode, intervening nodes, and the next table.
            i = next_table_index + 1
            continue
        result.append(node)
        i += 1

    return result

def _remove_formatters(nodes: list[Node]) -> list[Node]:
    """actually does the thing. assumes its inside TitleNode.nodes"""
    result = []
    for node in nodes:
        N = node
        if isinstance(N, (AlignNode, FormatterNode)):
            result.extend(_remove_formatters(N.nodes))
            continue
        elif isinstance(N, TextNode):
            N.styles = set()
            N.font_size = 1.0
        result.append(N)
    return result

def _remove_fmts_from_title(nodes: list[Node]) -> list[Node]:
    result = []
    for node in nodes:
        if isinstance(node, SectionNode):
            node.title.nodes = _remove_formatters(node.title.nodes)
        elif isinstance(node, TitleNode):
            node.nodes = _remove_formatters(node.nodes)
        elif isinstance(node, ContainerNode):
            node.nodes = _remove_fmts_from_title(node.nodes)
        result.append(node)
    return result

def _remove_breaks_from_title(nodes: list[Node]) -> list[Node]:
    """basically replace LineBreak from titles with space"""
    result = []
    for node in nodes:
        if isinstance(node, SectionNode):
            node.title = cast(TitleNode, _remove_breaks_from_title([node.title])[0])
        elif isinstance(node, TitleNode):
            node.nodes = _replace_templates(node.nodes, [LineBreakNode], TextNode(value=" "))
        elif isinstance(node, ContainerNode):
            node.nodes = _remove_breaks_from_title(node.nodes)
        result.append(node)
    return result

current_page = 1
# per page id count
def _add_ids(nodes: list[Node], parent_id="") -> list[Node]:
    global current_page
    id_count: dict[str, int] = {
        "other": 0
    }
    result = []
    for node in nodes:
        cls = get_cls(node) or "other"
        if isinstance(node, PageBreakNode):
            current_page += 1
            id_count = {"other": 0}
            node.id = f"p{current_page}_PageBreak"
        
        id_count[cls] = id_count.get(cls, 0) + 1
        nid = f"{parent_id}_{cls}{str(id_count[cls])}" if parent_id else f"{cls}{str(id_count[cls])}"
        node.id = f"p{current_page}_{nid}"

        if isinstance(node, (ImageNode, TableNode)):
            node.caption = _add_ids(node.caption, nid)
        
        if isinstance(node, SectionNode):
            tid = f"{nid}_Title{id_count.get("Title", 0) + 1}"
            node.title.id = f"p{current_page}_{tid}"
            node.title.nodes = _add_ids(node.title.nodes, tid)
        
        if isinstance(node, ContainerNode):
            node.nodes = _add_ids(node.nodes, nid if not isinstance(node, DocumentNode) else "") # type: ignore
        
        result.append(node)
    return result

def postprocess_ast(
    ast: DocumentNode,
    remove_tags=["noinclude"],
    fold_font_sizes=True,
    substitute_templates=True,
    remove_empty_text=True,
    remove_ws_from_title=True,
    merge_adjacent_textnodes=True,
    hierarchize_nodes=True,
    lift_titles_from_align=True,
    rm_ws_around_hw=True,
    join_hw=True,
    eval_sic=True,
    continue_lists=True,
    continue_tables=True,
    remove_fmts_from_title=True,
    remove_breaks_from_title=True,
    add_id=True,
    split_double_lb=True,
    img_src_prefix="",
    remove_templates: list[type]=[],
) -> DocumentNode:
    """
    Run all post-processing transformations on a DocumentNode with given configs
    
    Args:
        fold_font_sizes: fold big/small tags and apply font scaling.
        hierarchize_nodes: whether to put contents following a Title inside a Section.
            This creates a completely structured AST
        join_hw: Joins {{hws}} and {{hwe}} separated by newline/pagebreak/linebreak together to a single text
        eval_sic: puts the correct part of {{sic}} in the text
    """
    global PAGE_CNT
    PAGE_CNT = 0
    if remove_empty_text       : ast.nodes = _remove_empty_text(ast.nodes)
    if remove_tags             : ast.nodes = _remove_tags(ast.nodes, remove_tags)
    if substitute_templates    : ast.nodes = _substitute_templates(ast.nodes)
    if eval_sic                : ast.nodes = _eval_sic(ast.nodes)
    if fold_font_sizes         : ast.nodes = _fold_font_sizes(ast.nodes)
    if remove_ws_from_title    : ast.nodes = _remove_ws_from_title(ast.nodes)
    if lift_titles_from_align  : ast.nodes = _lift_titles_from_align(ast.nodes)
    if hierarchize_nodes       : ast.nodes = _hierarchize_nodes(ast.nodes)
    if continue_lists          : ast.nodes = _continue_lists(ast.nodes)
    if continue_tables         : ast.nodes = _continue_tables(ast.nodes)
    if rm_ws_around_hw         : ast.nodes = _rm_ws_around_hw(ast.nodes)
    if join_hw                 : ast.nodes = _join_hw(ast.nodes)
    if remove_breaks_from_title: ast.nodes = _remove_breaks_from_title(ast.nodes)
    if remove_fmts_from_title  : ast.nodes = _remove_fmts_from_title(ast.nodes)
    if remove_templates        : ast.nodes = _remove_templates(ast.nodes, remove_templates)
    if img_src_prefix          : ast.nodes = prefix_imgsrc(ast.nodes, img_src_prefix)
    if merge_adjacent_textnodes: ast.nodes = _merge_adjacent_textnode(ast.nodes)
    if split_double_lb         : ast.nodes = _split_double_lb(ast.nodes)
    if add_id                  : ast.nodes = _add_ids(ast.nodes)
    return ast
