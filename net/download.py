import os
import random
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from enum import Enum

from wiki_ast import *

API_URL = "https://ml.wikisource.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
class FileFormat(str, Enum):
    JSON = ".json"
    Wiki = ".wiki"


def urlopen_with_retry(
    request: urllib.request.Request,
    timeout: int = 60,
    max_retries: int = 8,
):
    for attempt in range(max_retries + 1):
        try:
            return urllib.request.urlopen(request, timeout=timeout)

        except urllib.error.HTTPError as e:
            if e.code not in (429, 503): raise
            if attempt == max_retries: raise
            retry_after = e.headers.get("Retry-After")
            if retry_after:
                try:
                    delay = float(retry_after)
                except ValueError:
                    try:
                        retry_time = parsedate_to_datetime(retry_after)
                        delay = (
                            retry_time - datetime.now(timezone.utc)
                        ).total_seconds()
                    except (ValueError, TypeError):
                        delay = 5
            else:
                delay = 5 * (2 ** attempt)

            # Never retry faster than the server permits.
            delay = max(5, delay)

            # Small jitter to avoid synchronized retries.
            delay += random.uniform(0, 1)

            print(
                f"HTTP {e.code}: Rate limited. "
                f"Retrying in {delay:.1f}s "
                f"(attempt {attempt + 1}/{max_retries})"
            )

            e.close()
            time.sleep(delay)

    raise RuntimeError("Maximum retries exceeded")

def download_file(
    headers: dict,
    file_url: str,
    filename: str,
    out_dir: str = ".",
) -> str:
    output_dir = Path(out_dir)

    # Extract filename from Commons URL if necessary
    if file_url.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(file_url)
        if "/wiki/File:" in parsed.path:
            file_url = parsed.path.split("/wiki/File:", 1)[1]
        elif "/wiki/Special:Redirect/file/" in parsed.path:
            file_url = parsed.path.split("/wiki/Special:Redirect/file/", 1)[1]
        else:
            raise ValueError(f"Unsupported Commons URL: {file_url}")
        file_url = urllib.parse.unquote(file_url)

    file_url = file_url.replace("_", " ").strip()

    if file_url.startswith("File:"):
        file_url = file_url[5:]

    if not file_url:
        raise ValueError("Invalid Commons filename")

    title = f"File:{file_url}"

    # Query Commons API
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "imageinfo",
        "iiprop": "url|timestamp|size|mime",
        "titles": title,
    }

    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{COMMONS_API}?{query}",
        headers=headers
    )

    with urlopen_with_retry(req, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    pages = data.get("query", {}).get("pages", [])

    if not pages or pages[0].get("missing"):
        raise FileNotFoundError(f"Commons file not found: {title}")
    imageinfo = pages[0].get("imageinfo", [])
    if not imageinfo:
        raise RuntimeError(f"No image information: {title}")

    info = imageinfo[0]
    image_url = info["url"]

    # Determine output filename
    if filename is None:
        filename = os.path.basename(
            urllib.parse.unquote(
                urllib.parse.urlparse(image_url).path
            )
        )

    output_path = output_dir / filename

    # Compare local and remote modification timestamps
    remote_time = datetime.fromisoformat(
        info["timestamp"].replace("Z", "+00:00")
    ).timestamp()

    if output_path.exists():
        local_time = output_path.stat().st_mtime

        if local_time >= remote_time:
            print(f"Up to date: {output_path}")
            return str(output_path)

    # Download original image
    download_req = urllib.request.Request(
        image_url,
        headers=headers
    )

    # Download to temporary file to avoid corrupting existing copies
    temp_path = output_path.with_name(output_path.name + ".part")

    try:
        with urlopen_with_retry(
            download_req,
            timeout=60
        ) as response:

            with open(temp_path, "wb") as f:
                while chunk := response.read(1024 * 1024):
                    f.write(chunk)

        # Set local modification time to remote timestamp
        os.utime(temp_path, (remote_time, remote_time))

        # Replace old file only after successful download
        os.replace(temp_path, output_path)

    finally:
        if temp_path.exists():
            temp_path.unlink()

    print(
        f"Downloaded: {output_path} "
        f"({info.get('width', '?')} × {info.get('height', '?')}, "
        f"{info.get('size', 0) / (1024 * 1024):.2f} MB)"
    )

    return str(output_path)

def download_images(images: list[ImageNode], username:str, email:str, dir: str | Path):
    """Downloads all image files from a book

    Args:
        username (str): Your wikimedia username
        email (str): Email used in wikimedia username
        nodes (list[ImageNode]): all image nodes
        directory (str | Path): folder to save image
    """
    dir = Path(dir)
    dir.mkdir(parents=True, exist_ok=True)

    downloaded = set()
    headers = {
        "User-Agent": (
            "WikisourceWikitextExporter/1.0 "
            f"(https://ml.wikisource.org/wiki/User:{username}; "
            f"{email})"
        )
    }

    for node in images:
        if node.target in downloaded:
            continue
        downloaded.add(node.target)
        try:
            filename = node.target
            fpath = dir / filename
            print(fpath)
            if Path(fpath).is_file():
                print(f"already exists: {node.target}")
            else:
                download_file(
                    headers,
                    node.target,
                    filename=filename,
                    out_dir=str(dir),
                )
                time.sleep(2)
        except Exception as e:
            print(f"Failed to download {node.target}: {e}")

class Title(str):
    ...

def _api_get(params: dict, headers: dict) -> dict:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{API_URL}?{query}",
        headers=headers
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_index_pages(index_title: str, headers:dict) -> list[Title]:
    titles = []

    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "list": "proofreadpagesinindex",
        "prppiititle": index_title,
        "prppiilimit": "500",
    }

    while True:
        data = _api_get(params, headers)

        items = data.get("query", {}).get(
            "proofreadpagesinindex", []
        )

        titles.extend(
            item["title"]
            for item in items
            if "title" in item
        )

        cont = data.get("continue", {}).get("prppiifrom")

        if not cont:
            break

        params["prppiicontinue"] = cont

    return titles


def _select_pages(
    titles: list[Title],
    pages: list[int] | None = None,
    start: int | None = None,
    end: int | None = None,
) -> list[Title]:

    if pages is not None:
        invalid = [p for p in pages if not 1 <= p <= len(titles)]

        if invalid:
            raise ValueError(f"Invalid page numbers: {invalid}")

        return [titles[p - 1] for p in pages]

    if start is not None or end is not None:
        start = start if start is not None else 1
        end = end if end is not None else len(titles)

        if start < 1 or end > len(titles) or start > end:
            raise ValueError("Invalid page range")

        return titles[start - 1:end]

    return titles


def _fetch_pages(titles: list[Title], headers) -> dict[Title, str]:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "titles": "|".join(titles),
    }

    data = _api_get(params, headers)
    result = {}

    for page in data.get("query", {}).get("pages", []):
        if page.get("missing"):
            print(f"Warning: page {page['title']} not found")
            continue

        title = page["title"]

        slots = page.get(
            "revisions", [{}]
        )[0].get("slots", {})

        content = slots.get("main", {}).get("content", "")

        result[title] = content

    return result


def _export_json(contents: dict[Title, str]) -> str:
    return json.dumps(
        contents,
        ensure_ascii=False,
        indent=2
    )


def _export_wikitext(
    selected: list[Title],
    contents: dict[Title, str],
    include_pagebreak_template: bool = False
) -> str:
    separator = "\n{{WikiPageBreak}}\n" if include_pagebreak_template else "\n"

    # Preserve the selected page order.
    pages = [
        contents[title]
        for title in selected
        if title in contents
    ]

    return separator.join(pages)


def download_book(
    title: str,
    username:str, email:str,
    pages: list[int] = [],
    page_range: tuple[int, int] = (-1, -1),
    format = FileFormat.Wiki,
    include_pagebreak_template=True,
    output_file=""
) -> str:
        # help="Insert {{WikiPageBreak}} between pages in TXT output"
    headers = {
        "User-Agent": (
            "WikisourceWikitextExporter/1.0 "
            f"(https://ml.wikisource.org/wiki/User:{username}; "
            f"{email})"
        )
    }
    titles = _get_index_pages(title, headers)

    print(f"Found {len(titles)} pages in {title}")

    if pages != []:
        selected = _select_pages(titles, pages=pages)
    elif page_range != (-1, -1):
        selected = _select_pages(titles, start=page_range[0], end=page_range[1])
    else:
        selected = titles

    if not selected:
        print("No pages selected.")
        return ""

    print(f"Downloading {len(selected)} pages...")

    contents: dict[Title, str] = {}
    for page in range(0, len(selected), 50):
        batch = selected[page:page + 50]

        batch_contents = _fetch_pages(batch, headers=headers)
        contents.update(batch_contents)

        print(
            f"Downloaded "
            f"{min(page + 50, len(selected))}/{len(selected)}"
        )

        time.sleep(0.2)
    out_str = ""
    if format == FileFormat.JSON:
        out_str = _export_json(contents)
    else:
        out_str = _export_wikitext(
            selected,
            contents,
            include_pagebreak_template=include_pagebreak_template
        )
    
    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(out_str)
            print(f"Saved wikitext to {output_file}")
    return out_str
