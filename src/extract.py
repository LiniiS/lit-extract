#!/usr/bin/env python3
"""
Extrator de metadados (título, abstract, autor, etc.) da Biblioteca Digital SBC SOL.

A SBC SOL (https://sol.sbc.org.br) não oferece exportação em lote de BibTeX.
Este script aceita a URL da página de resultados de busca e extrai os metadados
de cada artigo, percorrendo múltiplas páginas automaticamente.

Suporta exportação em CSV e BibTeX.
"""

import argparse
import csv
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}

TIMEOUT = 40
SLEEP_BETWEEN_REQUESTS = 0.6  # seja gentil com o servidor
MAX_PAGES = 200               # segurança anti-loop
DEFAULT_OUTPUT_DIR = Path("output")


def fetch_soup(session: requests.Session, url: str) -> BeautifulSoup:
    r = session.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


def normalize_ws(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def extract_article_links(results_soup: BeautifulSoup, base_url: str) -> list[str]:
    links = set()
    for a in results_soup.select("a[href]"):
        href = a.get("href", "").strip()
        if not href:
            continue
        abs_url = urljoin(base_url, href)

        if "/article/view/" in abs_url:
            links.add(abs_url.split("#")[0])

    return sorted(links)


def find_next_page(results_soup: BeautifulSoup, base_url: str) -> str | None:
    candidates = []

    for a in results_soup.select('a[rel="next"][href]'):
        candidates.append(a["href"])

    for a in results_soup.select("a[href]"):
        txt = normalize_ws(a.get_text()).lower()
        if txt in {"próximo", "proximo", "next", ">", "»"}:
            candidates.append(a.get("href"))

    for href in candidates:
        if href:
            return urljoin(base_url, href)

    return None


def extract_article_metadata(article_soup: BeautifulSoup) -> dict[str, str]:
    """Extrai título, abstract, autor, ano e journal das metatags OJS."""
    def meta(name=None, prop=None):
        if name:
            tag = article_soup.find("meta", attrs={"name": name})
            if tag and tag.get("content"):
                return normalize_ws(tag["content"])
        if prop:
            tag = article_soup.find("meta", attrs={"property": prop})
            if tag and tag.get("content"):
                return normalize_ws(tag["content"])
        return ""

    def meta_all(name: str) -> list[str]:
        tags = article_soup.find_all("meta", attrs={"name": name})
        return [normalize_ws(t["content"]) for t in tags if t.get("content")]

    title = (
        meta(name="citation_title") or
        meta(name="DC.Title") or
        meta(prop="og:title")
    )

    abstract = (
        meta(name="citation_abstract") or
        meta(name="DC.Description") or
        meta(prop="og:description")
    )

    authors = meta_all("citation_author")
    author = " and ".join(authors) if authors else ""

    year = (
        meta(name="citation_publication_date") or
        meta(name="citation_date")
    )
    if year and len(year) >= 4:
        year = year[:4]

    journal = (
        meta(name="citation_journal_title") or
        meta(name="citation_conference_title") or
        meta(name="DC.Source")
    )

    if not title:
        h1 = article_soup.select_one("h1")
        if h1:
            title = normalize_ws(h1.get_text())

    if not abstract:
        for sel in [
            ".item.abstract .value",
            ".obj_article_details .abstract",
            ".obj_article_details .item.abstract",
            "section.item.abstract",
            "div.item.abstract",
        ]:
            node = article_soup.select_one(sel)
            if node:
                abstract = normalize_ws(node.get_text())
                break

    return {
        "title": title,
        "abstract": abstract,
        "author": author,
        "year": year,
        "journal": journal,
    }


def bibtex_escape(s: str) -> str:
    """Escapa caracteres especiais para BibTeX."""
    if not s:
        return ""
    s = s.replace("\\", "\\\\")
    s = s.replace("{", "{{").replace("}", "}}")
    for char in ["&", "%", "$", "#", "_", "~", "^"]:
        s = s.replace(char, "\\" + char)
    return s


def generate_bibtex_key(entry: dict, index: int) -> str:
    """Gera chave única para entrada BibTeX."""
    author = entry.get("author", "") or "unknown"
    year = entry.get("year", "") or "n.d."
    first = author.split(" and ")[0].strip() if author else "unknown"
    parts = first.split()
    lastname = parts[-1] if parts else "unknown"
    lastname = re.sub(r"[^\w]", "", lastname)
    return f"{lastname}{year}{index}"


def rows_to_bibtex(rows: list[dict]) -> str:
    """Converte lista de registros para string BibTeX."""
    lines = []
    for i, row in enumerate(rows, 1):
        key = generate_bibtex_key(row, i)
        lines.append(f"@article{{{key},")
        if row.get("author"):
            lines.append(f"  author = {{{bibtex_escape(row['author'])}}},")
        if row.get("title"):
            lines.append(f"  title = {{{bibtex_escape(row['title'])}}},")
        if row.get("journal"):
            lines.append(f"  journal = {{{bibtex_escape(row['journal'])}}},")
        if row.get("year"):
            lines.append(f"  year = {{{row['year']}}},")
        if row.get("url"):
            lines.append(f"  url = {{{row['url']}}},")
        if row.get("abstract"):
            lines.append(f"  abstract = {{{bibtex_escape(row['abstract'])}}},")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Extrai título, abstract e metadados da Biblioteca Digital SBC SOL"
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="URL da página de resultados de busca da SOL",
    )
    parser.add_argument(
        "-o", "--output",
        default="sol_resultados",
        help="Nome base dos arquivos de saída (padrão: sol_resultados)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Diretório de saída (padrão: output/)",
    )
    parser.add_argument(
        "--format",
        choices=["both", "csv", "bib"],
        default="both",
        help="Formato de saída: csv, bib ou both (padrão: both)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=MAX_PAGES,
        help=f"Máximo de páginas de resultados (padrão: {MAX_PAGES})",
    )
    args = parser.parse_args()

    if not args.url:
        parser.error(
            "Informe a URL da busca. Exemplo:\n"
            "  python src/extract.py \"https://sol.sbc.org.br/busca/index.php/integrada/results?query=acessibilidade\""
        )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    all_article_urls = []
    next_url = args.url
    page_count = 0

    while next_url and page_count < args.max_pages:
        page_count += 1
        print(f"[results] page {page_count}: {next_url}")
        soup = fetch_soup(session, next_url)

        article_urls = extract_article_links(soup, next_url)
        all_article_urls.extend(article_urls)

        next_url = find_next_page(soup, next_url)
        time.sleep(SLEEP_BETWEEN_REQUESTS)

    seen = set()
    dedup_urls = []
    for u in all_article_urls:
        if u not in seen:
            seen.add(u)
            dedup_urls.append(u)

    print(f"\nTotal de artigos encontrados: {len(dedup_urls)}")

    rows = []
    for i, article_url in enumerate(dedup_urls, 1):
        print(f"[article] {i}/{len(dedup_urls)}: {article_url}")
        try:
            a_soup = fetch_soup(session, article_url)
            meta = extract_article_metadata(a_soup)
            row = {
                "url": article_url,
                "title": meta["title"],
                "abstract": meta["abstract"],
                "author": meta["author"],
                "year": meta["year"],
                "journal": meta["journal"],
            }
        except Exception as e:
            row = {
                "url": article_url,
                "title": "", "abstract": "", "author": "", "year": "", "journal": "",
            }
            print(f"  ! erro: {e}")

        rows.append(row)
        time.sleep(SLEEP_BETWEEN_REQUESTS)

    outputs = []
    if args.format in ("both", "csv"):
        out_csv = out_dir / f"{args.output}.csv"
        with open(out_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["url", "title", "abstract", "author", "year", "journal"])
            w.writeheader()
            w.writerows(rows)
        outputs.append(str(out_csv))

    if args.format in ("both", "bib"):
        out_bib = out_dir / f"{args.output}.bib"
        with open(out_bib, "w", encoding="utf-8") as f:
            f.write(rows_to_bibtex(rows))
        outputs.append(str(out_bib))

    print(f"\nOK! Salvo em: {', '.join(outputs)}")


if __name__ == "__main__":
    main()
