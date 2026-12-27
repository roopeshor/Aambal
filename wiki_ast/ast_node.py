from enum import Enum
from dataclasses import dataclass, field
from typing import Any

def _remove_space(value: str | None) -> str | None:
    """Normalize leading and trailing whitespace."""
    if value is None:
        return None
    return value.strip()


###### config/data classes
class TextStyle(Enum):
    Bold = "bold"
    Italic = "italic"
    Underline = "underline"
    Strike = "strike"
    Sup = "superscript"
    Sub = "subscript"
    Mono = "monospace"

@dataclass(slots=True)
class TemplateArgument:
    name: str
    value: str
    nodes: list[Node] = field(default_factory=list)
    positional: bool = True

    def __post_init__(self):
        self.name = _remove_space(self.name) or ""


@dataclass(slots=True, kw_only=True)
class Node:
    id:str=""
    # base class
    pass

@dataclass(slots=True)
class ContainerNode(Node):
    nodes: list[Any] = field(default_factory=list)

@dataclass(slots=True)
class SingletonNode(Node): ...

@dataclass(slots=True)
class DocumentNode(ContainerNode):
    nodes: list[Node] = field(default_factory=list)

########## Text Based ###########

@dataclass(slots=True)
class TextNode(SingletonNode):
    value: str
    styles: set[TextStyle] = field(default_factory=set)
    font_size: float = 1.0

@dataclass(slots=True)
class RawNode(SingletonNode):
    value: str = ""

@dataclass(slots=True)
class TeXNode(SingletonNode):
    value: str
    display: bool = False

@dataclass(slots=True)
class LinkNode(SingletonNode):
    target: str = ""
    label: str | None = None
    def __post_init__(self):
        self.target = _remove_space(self.target) or ""
        self.label = _remove_space(self.label)

@dataclass(slots=True)
class WikiLinkNode(LinkNode):
    fragment: str | None = None

    def __post_init__(self):
        super().__post_init__()
        self.fragment = _remove_space(self.fragment)

@dataclass(slots=True)
class ExternalLinkNode(LinkNode): ...


########## Structs #############
@dataclass(slots=True)
class HTMLNode(ContainerNode):
    nodes: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    tag: str = ""
    self_closing: bool = False

@dataclass
class ListNode(ContainerNode):
    nodes: list[ListItemNode] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    ordered: bool = False

@dataclass
class ListItemNode(ContainerNode): 
    nodes: list[Node] = field(default_factory=list)

@dataclass(slots=True)
class ImageNode(SingletonNode):
    target: str = ""
    caption: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    options: list[str] = field(default_factory=list)
    print_width: str = "0.8"

@dataclass(slots=True)
class LineBreakNode(SingletonNode):
    pass

@dataclass(slots=True)
class TitleNode(ContainerNode):
    nodes: list[Node] = field(default_factory=list)
    level: int = 0
    attrs: dict[str, Any] = field(default_factory=dict)
    numbered: bool = True

@dataclass(slots=True)
class SectionNode(ContainerNode):
    title: TitleNode = field(default_factory=TitleNode)
    nodes: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    level: int = 0

########## Misc #############
@dataclass(slots=True)
class CommentNode(SingletonNode):
    value: str

@dataclass(slots=True)
class FormatterNode(ContainerNode):
    """Semantic inline formatter such as sup, sub, or emph."""
    nodes: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    name: str = ""

@dataclass(slots=True)
class AlignNode(ContainerNode):
    nodes: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
    align: str = "left"

########## Table ###########

@dataclass(slots=True)
class TableNode(ContainerNode):
    nodes: list[TableRowNode|TableHeaderRow] = field(default_factory=list)
    caption: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)
@dataclass(slots=True)
class TableRowNode(ContainerNode):
    nodes: list[TableCellNode] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)

@dataclass(slots=True)
class TableCellNode(ContainerNode):
    nodes: list[Node] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)

@dataclass(slots=True)
class TableHeaderCell(TableCellNode): ...

@dataclass(slots=True)
class TableHeaderRow(TableRowNode): ...


########### templates ############

@dataclass(slots=True)
class TemplateNode(ContainerNode):
    name: str = ""
    nodes: list[TemplateArgument] = field(default_factory=list)
    attrs: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.name = (_remove_space(self.name) or "").lower()


@dataclass(slots=True)
class ParserFunctionNode(TemplateNode):
    """represents MediaWiki parser functions (such as
    {{#if:...}}, {{#expr:...}}, {{#switch:...}}, or {{#invoke:...}})
    """
    raw: str = ""

@dataclass(slots=True)
class RunningHeaderNode(SingletonNode):
    left: list[Node] = field(default_factory=list)
    center: list[Node] = field(default_factory=list)
    right: list[Node] = field(default_factory=list)

    # Used by the four-part RunningHeader variant.
    left_center: list[Node] = field(default_factory=list)
    right_center: list[Node] = field(default_factory=list)

@dataclass(slots=True)
class LcrNode(SingletonNode):
    left: list[Node] = field(default_factory=list)
    center: list[Node] = field(default_factory=list)
    right: list[Node] = field(default_factory=list)

@dataclass(slots=True)
class SICNode(SingletonNode):
    wrong: list[Node] = field(default_factory=list)
    right: list[Node] = field(default_factory=list)

@dataclass(slots=True)
class HWSNode(SingletonNode):
    start: TextNode
    full: TextNode

@dataclass(slots=True)
class HWENode(SingletonNode):
    end: TextNode
    full: TextNode

@dataclass(slots=True)
class PageBreakNode(SingletonNode):
    page: int

class Cntn(str, Enum):
    UL = "ul"
    OL = "ol"
    Table = "table"

@dataclass(slots=True)
class ContinueNode(SingletonNode):
    # continuing item: ol-li, ul-li, table, etc.
    item: Cntn
    args: dict = field(default_factory=dict)