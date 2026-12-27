from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from wiki_ast.ast_node import *


@dataclass
class LatexConfig:
    font_size: float
    line_spacing: float
    image_width: str
    wiki_base_url: str
    emit_document: bool
    preamble_extra: str
    preamble_base: str
    def __init__(self,
        font_size: float = 12,
        line_spacing: float = 1.2,
        image_width: str = r"0.8\linewidth",
        wiki_base_url: str = "",
        emit_document: bool = True,
        preamble_base: str = "",
        preamble_extra: str = "",
    ):
        self.font_size = font_size
        self.line_spacing = line_spacing
        self.image_width = image_width
        self.wiki_base_url = wiki_base_url
        self.emit_document = emit_document
        self.preamble_extra = preamble_extra
        if not preamble_base:
            self.preamble_base = (r"""\documentclass[twoside]{book}
\usepackage{fontspec}
\usepackage{graphicx}
\usepackage{adjustbox}
\usepackage{ulem}
\usepackage{hyperref}
\usepackage{array}
\usepackage{longtable}
\usepackage{xltabular}
\usepackage{amsmath,amssymb}
\usepackage{polyglossia}
\usepackage{svg}
\usepackage{geometry}
\usepackage{bookmark}
\usepackage{fancyhdr}
\usepackage{titlesec}
\usepackage[justification=centering]{caption}
"""
rf"\usepackage[fontsize={self.font_size}pt]{{scrextend}}"
r"""
\setdefaultlanguage{malayalam}
\setotherlanguage{english}
\setmainfont[Script=Malayalam]{RIT Rachana}
\newfontfamily\malayalamfont[Script=Malayalam, HyphenChar=None]{RIT Rachana}
\setlanghyphenmins{malayalam}{3}{4}
\linespread{1.2}
\widowpenalty=10000
\clubpenalty=10000
\raggedbottom
\sloppy

""")


class LatexGenerator:
    def __init__(self, config: LatexConfig | None = None):
        self.config = config or LatexConfig()

    def render_ast(self, node: Node) -> str:
        """converts AST to LaTeX. For compilable code, use generate_latex()"""
        return self.render(node)

    def generate_latex(self, node: Node) -> str:
        """converts AST to compilable LaTeX."""
        body = self.render(node)

        if not self.config.emit_document:
            return body
        return self.document_wrapper(body)


    def render_list_item(self, node: ListItemNode) -> str:
        return "\\item " + self.render_children(node.nodes)

    def render(self, node: Node) -> str:
        if node is None:
            return ""

        if isinstance(node, DocumentNode):
            return self.render_children(node.nodes)

        if isinstance(node, TextNode):
            return self.render_text(node)

        if isinstance(node, SectionNode):
            return self.render_section(node)
        
        if isinstance(node, TitleNode):
            return self.render_title(node)

        if isinstance(node, LineBreakNode):
            return r"\\"

        if isinstance(node, TeXNode):
            return self.render_tex(node)

        if isinstance(node, ImageNode):
            return self.render_image(node)

        if isinstance(node, AlignNode):
            return self.render_align(node)

        if isinstance(node, FormatterNode):
            return self.render_formatter(node)

        if isinstance(node, RunningHeaderNode):
            return self.render_running_header(node)

        if isinstance(node, LcrNode):
            return self.render_lcr(node)

        if isinstance(node, TableNode):
            return self.render_table(node)

        if isinstance(node, ListNode):
            return self.render_list(node)

        if isinstance(node, WikiLinkNode):
            return self.render_wikilink(node)

        if isinstance(node, ExternalLinkNode):
            return self.render_external_link(node)

        if isinstance(node, TemplateNode):
            return self.render_template(node)
        
        if isinstance(node, PageBreakNode):
            return self.render_pagebreak(node)
        
        if isinstance(node, ParserFunctionNode):
            return self.render_parser_function(node)

        if isinstance(node, CommentNode):
            return self.render_comment(node)

        if isinstance(node, RawNode):
            return node.value

        if isinstance(node, HTMLNode):
            return self.render_children(node.nodes)

        raise TypeError(
            f"Unsupported AST node: {type(node).__name__}"
        )

    def render_pagebreak(self, node: PageBreakNode):
        return f"%\n%%%%% Page Break: {node.page}%\n"

    def render_children(self, children: list[Node]) -> str:
        return "".join(self.render(child) for child in children)

    @staticmethod
    def escape_text(value: str) -> str:
        """
        Escape LaTeX special characters in ordinary text.
        This must NOT be used for TeXNode contents.
        """

        replacements = {
            "\\": r"\textbackslash{}",
            "{": r"\{",
            "}": r"\}",
            "#": r"\#",
            "$": r"\$",
            "%": r"\%",
            "&": r"\&",
            "_": r"\_",
            "^": r"\textasciicircum{}",
            "~": r"\textasciitilde{}",
            "―": r"\textemdash",
        }

        return "".join(
            replacements.get(char, char)
            for char in value
        )

    def render_text(self, node: TextNode) -> str:
        value = self.escape_text(node.value)

        # Font-size multiplier.
        if node.font_size != 1.0:
            size = self.config.font_size * node.font_size
            baseline = size * self.config.line_spacing

            value = (
                r"{\fontsize{" + f"{size:.3f}pt" + "}"
                + "{" + f"{baseline:.3f}pt" + "}"
                + r"\selectfont " + value + "}"
            )

        # Apply text styles.
        style_commands = {
            TextStyle.Bold: "textbf",
            TextStyle.Italic: "textit",
            TextStyle.Underline: "underline",
            TextStyle.Strike: "sout",
            TextStyle.Sup: "textsuperscript",
            TextStyle.Sub: "textsubscript",
            TextStyle.Mono: "texttt",
        }

        for style in node.styles:
            command = style_commands.get(style)
            if command:
                value = rf"\{command}{{{value}}}"

        return value

    def render_title(self, node: TitleNode) -> str:
        commands = {
            1: "chapter",
            2: "section",
            3: "subsection",
            4: "subsubsection",
            5: "paragraph",
        }

        title = self.render_children(node.nodes)
        command = commands.get(node.level)
        postfix = "" if node.numbered else "*"

        if command:
            heading = rf"\{command}{postfix}{{{title}}}" + "\n"
        else:
            heading = title

        return heading
    
    def render_section(self, node: SectionNode) -> str:
        title = self.render_title(node.title)
        return title + self.render_children(node.nodes)

    def render_tex(self, node: TeXNode) -> str:
        # TeX source is already LaTeX. Never escape it.
        if node.display:
            return (
                "\n\\[\n"
                + node.value.strip()
                + "\n\\]\n"
            )

        return "$" + node.value.strip() + "$"

    def render_formatter(self, node: FormatterNode) -> str:
        content = self.render_children(node.nodes)
        commands = {
            "sup": "textsuperscript",
            "sub": "textsubscript",
            "emph": "emph",
        }
        command = commands.get(node.name.casefold())
        if command:
            return rf"\{command}{{{content}}}"

        return content

    def render_center(self, children: list[Any]) -> str:
        content = self.render_children(children)
        return (
            "\\begin{center}\n"
            + content
            + "\n\\end{center}\n"
        )

    def render_align(self, node: AlignNode) -> str:
        content = self.render_children(node.nodes)
        environments = {
            "center": "center",
            "left": "flushleft",
            "right": "flushright",
        }

        environment = environments.get(node.align.casefold())
        if environment:
            return (
                f"\\begin{{{environment}}}\n"
                + content
                + f"\n\\end{{{environment}}}\n"
            )

        # Justified/default alignment.
        return content

    def render_running_header(
        self,
        node: RunningHeaderNode
    ) -> str:

        slots = [
            node.left,
            node.left_center,
            node.right_center,
            node.right,
        ]

        # Use three columns if the middle slots are empty.
        if not node.left_center and not node.right_center:
            slots = [
                node.left,
                node.center,
                node.right,
            ]

        cells = [
            self.render_children(slot)
            for slot in slots
        ]

        columns = "L" * len(cells)

        return (
            "\n\\noindent\newcolumntype{{L}}{>{\raggedright\arraybackslash}X}\n\\begin{xltabular}{\\textwidth}{"
            + columns
            + "}\n"
            + " & ".join(cells)
            + "\n\\end{{xltabular}}\n"
        )

    def render_lcr(self, node: LcrNode) -> str:
        cells = [
            self.render_children(node.left),
            self.render_children(node.center),
            self.render_children(node.right),
        ]
        return (
            "\n\\noindent\\begin{tabular*}{\\linewidth}"
            "{@{\\extracolsep{\\fill}}lcr}\n"
            + " & ".join(cells)
            + "\n\\end{tabular*}\n"
        )

    def render_template(self, node: TemplateNode) -> str:
        """
        Custom templates should normally have been converted
        into dedicated AST nodes by the postprocessor.
        """
        return (
            "\n% Unresolved template: "
            + node.name
            + "\n"
        )

    def render_parser_function(self, node: ParserFunctionNode) -> str:
        return (
            "\n% Unresolved parser function: "
            + node.raw
            + "\n"
        )

    def render_image(self, node: ImageNode) -> str:
        filename = node.target.strip()
        options = []
        for option in node.options:
            option = option.strip()
            if "=" in option:
                key, value = option.split("=", 1)
                if key.casefold() == "width":
                    options.append(f"width={value}")

            elif option.casefold() == "frameless":
                options.append(f"width={self.config.image_width}")

        if not options:
            options.append(f"width={self.config.image_width}")

        command = "includesvg" if filename.endswith("svg") else "includegraphics"
        include = (f"""\n\\maxsizebox{{{self.config.image_width}}}{{0.95\\textheight}}{{
\\{command}["""
            + ",".join(options)
            + "]{\\detokenize{\"" + filename + "\"}}\n}\n"
        )

        if node.caption:
            caption = self.render_children(node.caption)
            return (
                "\n\\begin{figure}[htbp]\n"
                "\\centering"
                + include +
                f"\\caption{{{caption}}}\n"
                "\\end{figure}\n"
            )

        return (
            "\n\\begin{center}\n"
            + include +
            "\\end{center}\n"
        )

    def render_wikilink(self, node: WikiLinkNode) -> str:
        label = node.label or node.target
        label = self.escape_text(label)
        if self.config.wiki_base_url:
            target = (
                self.config.wiki_base_url.rstrip("/")
                + "/"
                + node.target.replace(" ", "_")
            )
            return rf"\href{{{target}}}{{{label}}}"

        return label

    def render_external_link(
        self,
        node: ExternalLinkNode
    ) -> str:

        label = node.label or node.target
        label = self.escape_text(label)

        return rf"\href{{{node.target}}}{{{label}}}"

    def render_table(self, node: TableNode) -> str:
        column_count = max(
            (len(row.nodes) for row in node.nodes),
            default=1
        )

        column_spec = "|" + "|".join(
            ["L"] * column_count
        ) + "|"

        output = [
            "\n\\begin{center}\n\\newcolumntype{L}{>{\\raggedright\\arraybackslash}X}",
            f"\\begin{{xltabular}}{{\\textwidth}}{{{column_spec}}}",
            "\\hline",
        ]

        for row in node.nodes:

            cells = []

            for cell in row.nodes:
                content = self.render_children(cell.nodes)

                if isinstance(cell, TableHeaderCell):
                    content = r"\textbf{" + content + "}"

                cells.append(content)

            output.append(" & ".join(cells) + r" \\")
            output.append("\\hline")

        output.extend([
            "\\end{xltabular}\n",
            "\\end{center}\n",
        ])

        return "\n".join(output)

    def render_list(self, node: ListNode) -> str:
        environment = "enumerate" if node.ordered else "itemize"

        items = "\n".join(
            self.render_list_item(item)
            for item in node.nodes
        )

        return (
            f"\\begin{{{environment}}}\n"
            f"{items}\n"
            f"\\end{{{environment}}}"
        )


    def render_comment(self, node: CommentNode) -> str:
        return "% " + node.value.replace("\n", "\n% ") + "\n"

    def document_wrapper(self, body: str) -> str:
        return (
            f"{self.config.preamble_base}\n"
            f"{self.config.preamble_extra}\n"
            "\\begin{document}\n"
            + body +
            "\n\\end{document}\n"
        )


def render_ast(ast: Node, config: LatexConfig | None = None) -> str:
    return LatexGenerator(config).render_ast(ast)


def generate_latex(
    ast: DocumentNode,
    config: LatexConfig | None = None
) -> str:

    return LatexGenerator(config).generate_latex(ast)
