# Wiki AST
converts a wikitext to AST python object.
It can print the AST in Dart style constructor or JSON

## Usage:
### API
```py
from wiki_ast import build_ast, postprocess_ast, ast_repr

source = """
== <u>Title</u> ==

text"""

ast = postprocess_ast(build_ast(source))
print(ast_repr(ast))
```

Output:
```dart
Document {
  Text { "\n" },
  Section {
    title: Title {
      level: 2,
      Text {
        "Title",
        styles: [TextStyle.Underline],
      },
    },
    level: 2,
  },
}
```

### CLI
from one folder above:

```sh
py -m wiki_ast.cli input.wiki -f json -o output.json --indent 2
```

output.json:
```json
{
  "type": "Document",
  "nodes": [
    {
      "type": "Section",
      "title": {
        "type": "Title",
        "nodes": [
          {
            "type": "Text",
            "value": "Title",
            "styles": [
              "underline"
            ],
            "font_size": 1.0
          }
        ],
        "level": 2
      },
      "level": 2
    }
  ]
}
```