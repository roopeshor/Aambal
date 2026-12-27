from typing import Tuple, Union, Sequence

import wikitextparser as wtp

from wiki_ast.ast_node import *

WTPElement = Union[
    wtp.ParserFunction,
    wtp.Table,
    wtp.Template,
    wtp.WikiLink,
    wtp.WikiList,
    wtp.ExternalLink,
    wtp.Tag,
    wtp.Comment,
    wtp.Bold,
    wtp.Italic
]


SRC_CODE_TAGS = {
    "syntaxhighlight",
    "source",
    "pre",
}

HTML_HEADING_LEVELS = {
    "h1": 1,
    "h2": 2,
    "h3": 3,
    "h4": 4,
    "h5": 5,
    "h6": 6,
}

HTML_FORMATTING = {
    "b": TextStyle.Bold,
    "strong": TextStyle.Bold,
    "i": TextStyle.Italic,
    "em": TextStyle.Italic,
    "emph": TextStyle.Italic,
    "u": TextStyle.Underline,
    "s": TextStyle.Strike,
    "strike": TextStyle.Strike,
    "del": TextStyle.Strike,
    "code": TextStyle.Mono,
    "tt": TextStyle.Mono,
}
FORMATTER_TAGS = {
    "sup",
    "sub",
}
IMAGE_NAMESPACES = {
    "file",
    "image",
    "പ്രമാണം",
    "ചിത്രം",
}
IMAGE_OPTIONS = {
    "thumb",
    "thumbnail",
    "frame",
    "frameless",
    "left",
    "right",
    "center",
    "none",
    "border",
}

LIST_MARKERS = "*#"

ref_count = {

}

def _get_id(node: type) -> str:
    name = node.__name__
    if name in ref_count: 
        ref_count[name] += 1
    else:
        ref_count[name] = 1
    return f"{name}-{ref_count[name]}"

def _get_wiki_image_link(target: str) -> str|None:
    if target.startswith(":"):
        return None
    namespace, separator, filename = target.partition(":")
    if not separator:
        return None
    if namespace.strip().casefold() not in IMAGE_NAMESPACES:
        return None
    if not filename.strip():
        return None
    return filename

def parse_image_link(obj: wtp.WikiLink) -> ImageNode | None:
    filename = _get_wiki_image_link(obj.title.strip())
    if filename is None:
        return None
    # A leading colon makes this an ordinary link,
    # rather than an embedded image.
    raw_options = obj.text or ""
    options = []
    caption_parts = []
    for part in raw_options.split("|"):
        part = part.strip()
        if not part: continue
        lowered = part.casefold()
        if (
            lowered in IMAGE_OPTIONS
            or "=" in part
            or lowered.startswith("upright")
        ):
            options.append(part)
        else:
            caption_parts.append(part)
    cp = "|".join(caption_parts)
    return ImageNode(
        target=filename.strip(),
        caption=parse_inline(cp) or [],
        options=options
    )

def trim_inline_nodes(nodes: list[Node]) -> list[Node]:
    """
    Trim only the outer whitespace of an inline node sequence.
    Does not modify formatting or whitespace inside nested nodes.
    """
    nodes = list(nodes)
    while nodes and isinstance(nodes[0], TextNode):
        nodes[0].value = nodes[0].value.lstrip()
        if nodes[0].value:
            break
        nodes.pop(0)
    while nodes and isinstance(nodes[-1], TextNode):
        nodes[-1].value = nodes[-1].value.rstrip()
        if nodes[-1].value:
            break
        nodes.pop()
    return nodes

def insert_linebreak_before_table(source: str) -> tuple[str, list[int]]:
    """
    wikitextparser requires {| to start on a new line.
    This fx inserts a newline before table openers
    Returns:
        parse_source: Modified source used by wikitextparser.
        offset_map: Maps every parse_source boundary to its
                    corresponding original source boundary.
    """
    original = wtp.parse(source)
    # Do not interpret table-like text inside literal regions.
    nowiki_spans = []
    for tag in original.get_tags():
        if tag.name.casefold() in SRC_CODE_TAGS:
            nowiki_spans.append(tag.span)
    for comment in original.comments:
        nowiki_spans.append(comment.span)
    
    def is_protected(position: int) -> bool:
        return any(
            start <= position < end
            for start, end in nowiki_spans
        )
    
    output = []
    offset_map = [0]
    i = 0
    length = len(source)
    while i < length:
        if (source.startswith("{|", i) and not is_protected(i)):
            line_start = source.rfind("\n", 0, i) + 1
            prefix = source[line_start:i]
            # A table opener must start a new line.
            if prefix.strip(" :\0"):
                output.append("\n")
                offset_map.append(i)
        output.append(source[i])
        offset_map.append(i + 1)
        i += 1
    return "".join(output), offset_map

def original_slice(
    source: str,
    offset_map: list[int],
    start: int,
    end: int
) -> str:
    """Extract an original-source slice using transformed offsets."""
    return source[offset_map[start]:offset_map[end]]

def get_direct_objects(parsed: wtp.WikiText) -> list[Tuple[int, int, WTPElement]]:
    """returns all objects obtained by wtp and sorts them by the order in which they start"""
    collections: list[Sequence[WTPElement]] = [
        parsed.parser_functions,
        parsed.templates,
        parsed.wikilinks,
        parsed.external_links,
        parsed.get_tags(),
        parsed.comments,
        parsed.tables,
        parsed.get_bolds_and_italics(),
        parsed.get_lists()
    ]
    objects = []
    seen = set()
    for elements in collections:
        for element in elements:
            if element.parent() is not None:
                # will be covered by parent node
                continue
            start, end = element.span
            key = (start, end)
            if key in seen:
                # already covered text range
                continue
            seen.add(key)
            objects.append((start, end, element))
    srted = sorted(
        objects,
        key=lambda item: (item[0], -item[1])
    )
    return srted

def parse_table(table: wtp.Table) -> TableNode:
    """Converts a wikitable to Table node"""
    rows = []
    for row in table.cells(span=False):
        cells = []
        for cell in row:
            if cell is None:
                continue
            # Cell contents without the Wikitext cell delimiters.
            childs = parse_inline(cell.value.strip())
            cell_cls  = TableHeaderCell if cell.is_header else TableCellNode
            
            cells.append(cell_cls(nodes=childs, attrs=cell.attrs))
                
        # A row containing exclusively header cells is a header row.
        is_header_row = bool(cells) and all(
            isinstance(cell, TableHeaderCell)
            for cell in cells
        )
        row_cls = TableHeaderRow if is_header_row else TableRowNode
        rows.append(row_cls(nodes=cells))
    cap = table.caption.strip() if table.caption else ""
    return TableNode(
        attrs=table.attrs,
        caption=parse_inline(cap),
        nodes=rows
    )

LIST_MARKERS = "*#"

def parse_list(source: str, styles=None) -> ListNode:
    if styles is None:
        styles = set()

    root = ListNode(
        ordered=False,
        nodes=[]
    )

    # Stack contains (depth, list node, most recent list item).
    stack: list[Tuple[int, ListNode, ListItemNode|None]] = [(0, root, None)]

    for line in source.splitlines():
        stripped = line.lstrip()

        if not stripped or stripped[0] not in LIST_MARKERS:
            continue

        # Extract list markers.
        depth = 0
        while depth < len(stripped) and stripped[depth] in LIST_MARKERS:
            depth += 1

        markers = stripped[:depth]
        content = stripped[depth:].lstrip()

        # Find the list corresponding to this nesting level.
        while stack[-1][0] >= depth:
            stack.pop()

        # For nested lists, attach them to the previous list item.
        if depth > stack[-1][0] + 1:
            raise ValueError(f"Unexpected list depth: {depth}")

        if depth > 1 and stack[-1][2] is not None:
            parent_item = stack[-1][2]

            nested_list = ListNode(
                ordered=(markers[-1] == "#"),
                nodes=[]
            )

            parent_item.nodes.append(nested_list)
            current_list = nested_list
        else:
            current_list = root

        current_list.ordered = markers[-1] == "#"

        item = ListItemNode(
            nodes=parse_inline(content, styles)
        )

        current_list.nodes.append(item)
        stack.append((depth, current_list, item))

    return root

def parse_inline(
    source: str,
    styles: set[TextStyle] | None = None
) -> list[Node]:
    """parses content of each section"""
    if styles is None:
        styles = set()
    parse_source, offset_map = insert_linebreak_before_table(source)
    parsed = wtp.parse(parse_source)
    objects = get_direct_objects(parsed)
    nodes = []
    cursor = 0
    for start, end, obj in objects:
        if start < cursor:
            continue
        # Extract intervening text from the original source.
        if start > cursor:
            text = original_slice(source, offset_map, cursor, start)
            if text:
                nodes.append(
                    TextNode(
                        value=text,
                        styles=styles
                    )
                )

        raw = str(obj)
        if isinstance(obj, wtp.Template):
            nds = []
            for arg in obj.arguments:
                child_args = parse_inline(arg.value, styles)
                nds.append(
                    TemplateArgument(
                        name=arg.name,
                        value=arg.value,
                        positional=arg.positional,
                        nodes=child_args
                    )
                )
            nodes.append(
                TemplateNode(
                    name=obj.name,
                    nodes=nds
                )
            )
        elif isinstance(obj, wtp.WikiList):
            n = parse_list(raw, styles)
            nodes.append(n)
                
        elif isinstance(obj, wtp.ParserFunction):
            nodes.append(
                ParserFunctionNode(
                    name=obj.name,
                    raw=raw
                )
            )
        
        elif isinstance(obj, wtp.ExternalLink):
            nodes.append(
                ExternalLinkNode(
                    target=obj.url,
                    label=obj.text
                )
            )
        
        elif isinstance(obj, wtp.Comment):
            nodes.append(
                CommentNode(
                    value=obj.contents
                )
            )
        
        elif isinstance(obj, wtp.Table):
            nodes.append(parse_table(obj))
        
        elif isinstance(obj, wtp.Bold):
            nodes.extend(
                parse_inline(obj.text, styles | {TextStyle.Bold})
            )
        elif isinstance(obj, wtp.Italic):
            nodes.extend(
                parse_inline(obj.text, styles | {TextStyle.Italic})
            )

        elif isinstance(obj, wtp.WikiLink):
            image_node = parse_image_link(obj)
            if image_node is not None:
                nodes.append(image_node)
            else:
                nodes.append(
                    WikiLinkNode(
                        target=obj.title,
                        label=obj.text,
                        fragment=obj.fragment
                    )
                )
        
        elif isinstance(obj, wtp.Tag):
            name = obj.name.casefold()
            contents = obj.contents
            if name in FORMATTER_TAGS:
                nodes.append(
                    FormatterNode(
                        name=name,
                        nodes=parse_inline(contents or "", styles)
                    )
                )
            elif name in HTML_HEADING_LEVELS:
                title_nodes = trim_inline_nodes(
                    parse_inline(contents or "", styles)
                )
                nodes.extend([
                    TextNode(value="\n\n"),
                    TitleNode(
                        nodes=title_nodes,
                        level=HTML_HEADING_LEVELS[name],
                    )
                ])
            elif name in HTML_FORMATTING:
                nodes.extend(
                    parse_inline(
                        contents or "",
                        styles | {HTML_FORMATTING[name]}
                    )
                )
            elif name in SRC_CODE_TAGS:
                children:list[Node] = [RawNode(value=contents)] if contents is not None else []
                nodes.append(
                    HTMLNode(
                        tag=obj.name,
                        nodes=children,
                        self_closing=contents is None
                    )
                )
            elif name == "br":
                nodes.append(LineBreakNode())
                # Consume the newline immediately following <br/>.
                if source[end:end + 2] == "\r\n": end += 2
                elif source[end:end + 1] == "\n": end += 1

            elif name == "center":
                nodes.append(
                    AlignNode(
                        align="center",
                        nodes=parse_inline(contents or "", styles)
                    )
                )
            elif name == "nowiki":
                nodes.append(
                    TextNode(
                        value=contents if contents else "",
                    )
                )
            elif name == "math":
                attrs = obj.attrs or {}
                nodes.append(
                    TeXNode(
                        value=contents or "",
                        display=(
                            attrs.get("display", "").casefold() == "block"
                        )
                    )
                )
            else:
                children = (
                    parse_inline(contents, styles)
                    if contents is not None else []
                )
                nodes.append(
                    HTMLNode(
                        tag=obj.name,
                        nodes=children,
                        self_closing=contents is None
                    )
                )
        cursor = end
    # Append remaining original source.
    if cursor < len(parse_source):
        text = original_slice(
            source,
            offset_map,
            cursor,
            len(parse_source)
        )
        if text:
            nodes.append(
                TextNode(
                    value=text,
                    styles=set(styles)
                )
            )
    return nodes

def build_ast(source: str) -> DocumentNode:
    """Constructs entire document tree"""

    parsed = wtp.parse(source)
    root = DocumentNode()
    sections = parsed.get_sections(include_subsections=False)
    stack = []

    for section in sections:
        children = parse_inline(section.contents)
        if section.level == 0:
            root.nodes.extend(children)
            stack.clear()
            continue
        node = TitleNode(
            nodes=trim_inline_nodes(
                parse_inline(section.title or "")
            ),
            level=section.level,
        )
        while stack and stack[-1].level >= node.level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            root.nodes.append(node)
        stack.append(node)
    return root