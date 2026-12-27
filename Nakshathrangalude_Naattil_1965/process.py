from typing import cast
from pathlib import Path
import re

from wiki_ast import (
    build_ast,
    postprocess_ast,
    dart_repr,
    Node,
    list_nodes,
    ImageNode,
    SectionNode,
    ContainerNode,
    TitleNode,
    TextNode,
    prefix_imgsrc,
)
from wiki_gen.latex import generate_latex, LatexConfig
from net.download import download_book, download_images
from vars.info import EMAIL, USERNAME

DOC = "Nakshathrangalude_Naattil_1965"
FOLDER = Path(DOC)

wikitext = ""
downloaded = False
if not downloaded:
    wikitext = download_book(
        f"സൂചിക:{DOC}.pdf",
        username=USERNAME,
        email=EMAIL,
        page_range=(9, 91),
        output_file=f"{DOC}/wikitext.wiki"
    )
else:
    with open(FOLDER / "wikitext.wiki", "r") as f:
        wikitext = f.read()

ast = build_ast(wikitext)
ast = postprocess_ast(ast)

def remove_heading_numbering(nodes: list[Node] | TitleNode) -> list[Node] | TitleNode:
    if isinstance(nodes, TitleNode):
        if isinstance(nodes.nodes[0], TextNode):
            if nodes.level == 1:
                nodes.nodes[0].value = re.sub(r"^അദ്ധ്യായം \d+\s*", "", nodes.nodes[0].value)
            else: 
                nodes.nodes[0].value = re.sub(r"^(\d+\s*\.?)+\s*", "", nodes.nodes[0].value)
        return nodes
    results = []
    for node in nodes:
        if isinstance(node, SectionNode):
            node.title = cast(TitleNode, remove_heading_numbering(node.title))
        if isinstance(node, ContainerNode):
            node.nodes = cast(list[Node], remove_heading_numbering(node.nodes))
        results.append(node)
    return results

ast.nodes = cast(list[Node], remove_heading_numbering(ast.nodes))

nodes = list_nodes(ast.nodes)
images = cast(list[ImageNode], nodes[ImageNode])

download_images(
    images=images,
    username=USERNAME,
    email=EMAIL,
    dir=FOLDER / "figs"
)

ast.nodes = prefix_imgsrc(ast.nodes, "figs/")
## save things for inspection:
with open(FOLDER / "wikitext.dart", "w") as f:
    f.write(dart_repr(ast))

tex = generate_latex(
    ast,
    LatexConfig(
        font_size=11,
        preamble_extra=r"""
\hypersetup{
    pdftitle={നക്ഷത്രങ്ങളുടെ നാട്ടിൽ},
    pdfauthor={Wikisource},
    pdfdisplaydoctitle=true,
    pdfkeywords={Astronomy, General Science}
}

\geometry{
  paperwidth=6in,
  paperheight=9in,
  inner=2cm,  % Left margin on odd pages, right margin on even pages
  outer=1.5cm,    % Right margin on odd pages, left margin on even pages
  top=2cm,
  bottom=2cm,
  headheight=20pt
}

\titleformat{\chapter}[display]
  {\normalfont\fontsize{20}{22}\selectfont\bfseries\centering}
  {\centering അദ്ധ്യായം \thechapter:}
  {0.2em}
  {}

% Section numbering: 1.1 Title
\titleformat{\section}
  {\normalfont\Large\bfseries}
  {\thesection}
  {1em}
  {}

% only show chap name in the header
\renewcommand{\chaptermark}[1]{\markboth{#1}{}}

\pagestyle{fancy}
\fancyhf{} % clear defaults

\fancyfoot[C]{\thepage}
\fancyhead[L]{നക്ഷത്രങ്ങളുടെ നാട്ടിൽ}
\fancyhead[R]{\leftmark}
\fancypagestyle{plain}{
  \fancyhf{}
  \fancyfoot[C]{\thepage}
  \renewcommand{\headrulewidth}{0pt}
}

"""
    )
)

with open(FOLDER / "wikitext.tex", "w") as f:
    f.write(tex)