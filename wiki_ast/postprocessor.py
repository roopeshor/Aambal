from wiki_ast.ast_node import *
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
}

FONT_SCALAR_TAGS = {
    "big": 1.2,
    "small": .8
}

PAGE_CNT = 0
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
    src = _get_positional_non_node_arg(template, 0)
    caption = _get_positional_non_node_arg(template, 1)
    fig_align = _get_positional_non_node_arg(template, 2)
    cap_pos = _get_positional_non_node_arg(template, 3)
    return ImageNode(
        target=src,
        caption=caption,
        attrs={
            "fig_align": fig_align,
            "cap_pos": cap_pos,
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

def _make_pagebreak(template: TemplateNode) -> PageBreakNode:
    global PAGE_CNT
    PAGE_CNT += 1
    return PageBreakNode(page=PAGE_CNT)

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
            # matching full value
            if last_hws_i >= 0 and N.value == result[last_hws_i].value:
                continue
        elif isinstance(N, ContainerNode):
            last_hws_i = -1
            N.nodes = _join_hw(N.nodes)
        elif not isinstance(N, (CommentNode, PageBreakNode)):
            last_hws_i = -1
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
            elif template_type == "pagebreak": N = _make_pagebreak(N)
            elif template_type == "continue":
                if N.nodes[0].value == "ol" or N.nodes[0].value == "ul":
                    level = int(N.nodes[1].value) if len(N.nodes) > 1 else 1
                    item = Cntn.OL if N.nodes[0].value == "ol" else Cntn.UL
                    N = ContinueNode(
                        item=item,
                        args={
                            "level": level
                        }
                    )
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

def _remove_ws_from_titles(nodes: list[Node]) -> list[Node]:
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

def is_list_node(node):
    return isinstance(node, ListNode)


def is_pagebreak(node):
    return isinstance(node, PageBreakNode)


def is_continue(node):
    return isinstance(node, ContinueNode)


def is_whitespace(node):
    return isinstance(node, TextNode) and not node.value.strip()


def get_continue_type(node):
    """Return 'ol' or 'ul' from a ContinueNode."""
    return getattr(node, "item", None)


def list_matches_continue(list_node, continue_node):
    """Check whether a list matches a Continue marker."""
    item_type = get_continue_type(continue_node)

    if item_type == "ol":
        return list_node.ordered is True

    if item_type == "ul":
        return list_node.ordered is False

    return False


def find_previous_list(nodes, continue_node):
    """
    Find the nearest preceding compatible list.

    Only PageBreak and whitespace nodes are allowed between
    the list and the Continue marker.
    """
    for index in range(len(nodes) - 1, -1, -1):
        node = nodes[index]

        if is_list_node(node):
            if list_matches_continue(node, continue_node):
                return index
            return None

        if is_pagebreak(node) or is_whitespace(node):
            continue

        return None

    return None


def _continue_lists(nodes: list[Node]) -> list[Node]:
    """
    Merge fragmented lists across page breaks.

    A ContinueNode identifies the type of list being continued.
    Intervening nodes are moved into the previous list's last item.
    The next matching ListNode is merged into that list.
    """

    result: list[Node] = []

    active_list: ListNode | None = None
    active_item: ListItemNode | None = None
    active_list_continue: ContinueNode | None = None

    for node in nodes:
        if active_list is not None:
            if isinstance(node, ListNode):
                if list_matches_continue(node, active_list_continue):
                    active_list.nodes.extend(node.nodes)

                    # The list continuation is complete.
                    active_list = None
                    active_item = None
                    active_list_continue = None
                    continue

                # A different list starts: end the continuation.
                active_list = None
                active_item = None
                active_list_continue = None

            elif isinstance(node, ContinueNode):
                if list_matches_continue(active_list, node):
                    active_list_continue = node
                    continue

            else:
                # Inline content between the two list fragments
                # belongs to the previous list item.
                if active_item is not None:
                    active_item.nodes.append(node)
                    continue

        if isinstance(node, ContinueNode):
            list_index = find_previous_list(result, node)

            if list_index is not None:
                candidate = result[list_index]

                if not isinstance(candidate, ListNode):
                    result.append(node)
                    continue

                active_list = candidate
                active_list_continue = node

                if not active_list.nodes:
                    active_list = None
                    active_list_continue = None
                    result.append(node)
                    continue

                active_item = active_list.nodes[-1]

                # Move everything between the list and Continue
                # into the previous list item's nodes.
                trailing_nodes = result[list_index + 1:]
                del result[list_index + 1:]

                active_item.nodes.extend(trailing_nodes)

                # Avoid this template in output.
                continue

        result.append(node)

    return result

def postprocess_ast(
    ast: DocumentNode,
    remove_tags=["noinclude"],
    fold_font_sizes=True,
    substitute_templates=True,
    remove_empty_text=True,
    remove_ws_from_titles=True,
    merge_adjacent_textnodes=True,
    hierarchize_nodes=True,
    lift_titles_from_align=True,
    rm_ws_around_hw=True,
    join_hw=True,
    eval_sic=True,
    continue_lists=True,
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
    if remove_ws_from_titles   : ast.nodes = _remove_ws_from_titles(ast.nodes)
    if hierarchize_nodes       : ast.nodes = _hierarchize_nodes(ast.nodes)
    if lift_titles_from_align  : ast.nodes = _lift_titles_from_align(ast.nodes)
    if continue_lists          : ast.nodes = _continue_lists(ast.nodes)
    if rm_ws_around_hw         : ast.nodes = _rm_ws_around_hw(ast.nodes)
    if join_hw                 : ast.nodes = _join_hw(ast.nodes)
    if merge_adjacent_textnodes: ast.nodes = _merge_adjacent_textnode(ast.nodes)

    return ast
