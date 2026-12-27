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
