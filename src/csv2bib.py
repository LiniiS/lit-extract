#!/usr/bin/env python3
"""
Conversor de CSV (formato SpringerLink) para BibTeX.

Exporte resultados de busca da SpringerLink como CSV e use este script
para gerar um arquivo .bib compatível com plataformas de revisão
sistemática (Rayyan, Covidence, etc.) e gerenciadores de referências.
"""

import argparse
import csv
import html
import re
import sys
from pathlib import Path

DEFAULT_OUTPUT_DIR = Path("output")

# Mapeamento: coluna SpringerLink -> campo BibTeX
SPRINGER_TO_BIB = {
    "Item Title": "title",
    "Publication Title": "journal",
    "Book Series Title": "series",
    "Journal Volume": "volume",
    "Journal Issue": "number",
    "Item DOI": "doi",
    "Authors": "author",
    "Publication Year": "year",
    "URL": "url",
    "Content Type": "_content_type",
}

CONTENT_TYPE_TO_BIB = {
    "article": "article",
    "chapter": "incollection",
    "conference paper": "inproceedings",
    "book": "book",
    "book section": "incollection",
    "reference work entry": "incollection",
    "protocol": "misc",
}


def parse_authors_springer(authors_str: str) -> str:
    if not authors_str or not authors_str.strip():
        return ""
    s = " ".join(authors_str.split())
    s = re.sub(r"(?<=[a-zà-ÿ]{3})(?=[A-ZÀ-Ÿ])", " and ", s)
    return s


def clean_html_entities(text: str) -> str:
    if not text:
        return ""
    return html.unescape(text)


def bibtex_escape(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\\", "\\\\")
    s = s.replace("{", "{{").replace("}", "}}")
    for char in ["&", "%", "$", "#", "_", "~", "^"]:
        s = s.replace(char, "\\" + char)
    return s


def generate_bibtex_key(row: dict, index: int) -> str:
    authors = row.get("author", "") or "unknown"
    year = row.get("year", "") or "n.d."
    first = authors.split(" and ")[0].strip() if authors else "unknown"
    parts = first.split()
    lastname = parts[-1] if parts else "unknown"
    lastname = re.sub(r"[^\w]", "", lastname)
    return f"{lastname}{year}{index}"


def content_type_to_bib(content_type: str) -> str:
    if not content_type:
        return "misc"
    return CONTENT_TYPE_TO_BIB.get(content_type.strip().lower(), "misc")


def row_to_bib(row: dict, index: int) -> str:
    content_type = row.pop("_content_type", "")
    bib_type = content_type_to_bib(content_type)

    if bib_type in ("incollection", "inproceedings") and row.get("journal"):
        row["booktitle"] = row.pop("journal", "")

    key = generate_bibtex_key(row, index)

    lines = [f"@{bib_type}{{{key},"]
    for attr, value in row.items():
        if not value or attr.startswith("_"):
            continue
        value = str(value).strip()
        if attr == "author":
            value = parse_authors_springer(value)
        value = clean_html_entities(value)
        value = bibtex_escape(value)
        if attr == "url" and value.startswith("http"):
            lines.append(f'  url = {{{value}}},')
        else:
            lines.append(f'  {attr} = {{{value}}},')
    lines.append("}")
    return "\n".join(lines)


def springer_csv_to_bib(
    csv_path: str | Path,
    output_path: str | Path | None = None,
    delimiter: str = ",",
) -> str:
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {csv_path}")

    entries = []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        for row in reader:
            bib_row = {}
            for col, val in row.items():
                if not val or not val.strip():
                    continue
                bib_attr = SPRINGER_TO_BIB.get(col.strip())
                if bib_attr:
                    bib_row[bib_attr] = val.strip()
            if bib_row.get("title"):
                entries.append(bib_row)

    bib_lines = []
    for i, entry in enumerate(entries, 1):
        bib_lines.append(row_to_bib(entry.copy(), i))
        bib_lines.append("")

    bib_content = "\n".join(bib_lines)

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(bib_content, encoding="utf-8")
        print(f"Salvo: {output_path} ({len(entries)} entradas)", file=sys.stderr)

    return bib_content


def main():
    parser = argparse.ArgumentParser(
        description="Converte CSV (SpringerLink) para BibTeX"
    )
    parser.add_argument(
        "csv_file",
        help="Arquivo CSV exportado da SpringerLink",
    )
    parser.add_argument(
        "-o", "--output",
        help="Arquivo .bib de saída (padrão: output/<nome_do_csv>.bib)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Diretório de saída quando -o não especifica caminho (padrão: output/)",
    )
    parser.add_argument(
        "-d", "--delimiter",
        default=",",
        help="Delimitador do CSV (padrão: ,)",
    )
    args = parser.parse_args()

    output_path = args.output
    if not output_path:
        output_path = args.output_dir / (Path(args.csv_file).stem + ".bib")

    try:
        bib = springer_csv_to_bib(
            args.csv_file,
            output_path,
            delimiter=args.delimiter,
        )
    except FileNotFoundError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
