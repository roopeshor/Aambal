import argparse
from pathlib import Path

from wiki_ast.parser import build_ast
from wiki_ast.postprocessor import postprocess_ast
from wiki_ast.printers import json_repr, dart_repr, ast_repr

def main():
    cli = argparse.ArgumentParser(
        description="Convert MediaWiki Wikitext into AST-based JSON."
    )

    cli.add_argument("input", help="Input .wiki file")
    cli.add_argument(
        "-f", "--format",
        type=str,
        default="dart",
        help="Output format (json/dart/ast)"
    )
    cli.add_argument("-o", "--output", help="Output file (json or dart)")
    cli.add_argument(
        "--indent",
        type=int,
        default=2,
        help="indentation (default: 2)"
    )

    args = cli.parse_args()
    source = Path(args.input).read_text(encoding="utf-8")

    ast = postprocess_ast(build_ast(source))
    
    out = ""
    if args.format == "ast": out = ast_repr(ast, 0, args.indent)
    elif args.format == "json": out = json_repr(ast, args.indent)
    else: out = dart_repr(ast, args.indent)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out)
    else:
        print(out)

if __name__ == "__main__":
    main()
