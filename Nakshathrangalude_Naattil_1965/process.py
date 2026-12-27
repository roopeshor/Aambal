import re
from typing import cast
from pathlib import Path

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
    LineBreakNode,
    prefix_imgsrc,
    substitute_nodes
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

SUBSTITUTIONS = {
    "p40_Section5_Image1": {
        "target": "File:Full_moon,_March_13,_2025._Taken_with_a_Nikon_Z6II_camera_and_Sigma_150-600mm_f_5-6.3_DG_OS_HSM_lens.jpg",
        "print_width": ".5",
        "caption": [
            TextNode(value="പൂൎണ്ണചന്ദ്രൻ"),
            LineBreakNode(),
            TextNode(value=" by Neuroforever, Wikimedia Commons, CC BY-SA 4.0"),
        ]
    }
}
ast.nodes = substitute_nodes(ast.nodes, SUBSTITUTIONS)

nodes = list_nodes(ast.nodes)
images = cast(list[ImageNode], nodes[ImageNode])

download_images(
    images=images,
    username=USERNAME,
    email=EMAIL,
    dir=FOLDER / "figs"
)


SUBSTITUTIONS = {
    "p34_Section5_Image1": {
        "target": "Luna-3.jpg",
        "print_width": ".5",
    },
    "p37_Section5_Image1": {
        "target": "andromeda.jpeg",
        "print_width": ".8",
    },
}
ast.nodes = substitute_nodes(ast.nodes, SUBSTITUTIONS)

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