# Aambal
A publishing system to fetch Wikisource text, parse it, convert to AST, then translate it to latex for typesetting.
Still WIP

## Running
For now [Nakshathrangalude_Naattil_1965](https://ml.wikisource.org/wiki/സൂചിക:Nakshathrangalude_Naattil_1965.pdf) has been tested. see [Nakshathrangalude_Naattil_1965/process.py](./Nakshathrangalude_Naattil_1965/process.py) for all steps

For Getting started:
```sh
pip install -r requirements.txt
py -m Nakshathrangalude_Naattil_1965.process
cd Nakshathrangalude_Naattil_1965
xelatex --shell-escape wikitext.tex
```

Once you have downloaded the wikitext, you can comment [L28-L34](Nakshathrangalude_Naattil_1965/process.py#L28-L34) and uncomment [L37-L38](Nakshathrangalude_Naattil_1965/process.py#L37-L38) to avoid unnecessary server load. Images are cached by default. Use your Wikimedia username and email in `vars/info.py` file (for making header request):
```py
USERNAME="your username"
EMAIL="your email"
```

More about subparts are given below:

## Wiki AST
converts a wikitext to AST python object.
It can print the AST in Dart style constructor or JSON

### Usage:
### API
```py
from wiki_ast import build_ast, postprocess_ast, dart_repr

source = """
{{heading|Title|1}}

'''xyz'''
"""

ast = postprocess_ast(build_ast(source))
print(dart_repr(ast))
```

Output:
```dart
Document(
  nodes: [
    Text(value: "\n\n\n"),
    Section(
      nodes: [
        Text(
          value: "\n\nxyz\n",
          styles: {TextStyle.Bold}
        ),
      ],
      title: Title(
        nodes: [
          Text(value: "Title"),
        ],
        level: 1
      ),
      level: 1
    ),
  ]
)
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
      "type": "Text",
      "value": "\n\n\n",
      "font_size": 1.0
    },
    {
      "type": "Section",
      "nodes": [
        {
          "type": "Text",
          "value": "\n\nxyz\n",
          "styles": [
            "bold"
          ],
          "font_size": 1.0
        }
      ],
      "title": {
        "type": "Title",
        "nodes": [
          {
            "type": "Text",
            "value": "Title",
            "font_size": 1.0
          }
        ],
        "level": 1
      },
      "level": 1
    }
  ]
}
```