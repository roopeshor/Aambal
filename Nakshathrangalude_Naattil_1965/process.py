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
downloaded = 1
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

ast = build_ast(wikitext)
ast = postprocess_ast(ast)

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

preamble = ""
with open(FOLDER / "preamble.sty", "r") as f:
    preamble = f.read()

tex = generate_latex(
    ast,
    LatexConfig(font_size=11, preamble=preamble)
)

with open(FOLDER / "wikitext.tex", "w") as f:
    f.write(tex)