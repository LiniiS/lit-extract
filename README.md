# Lit Extract

Ferramentas para extração e conversão de referências bibliográficas para revisões sistemáticas da literatura (RSL). Útil para pesquisadores que conduzem RSL em computação e áreas afins.

Resolve duas dores comuns:

1. **SBC SOL** — A [Biblioteca Digital da SBC](https://sol.sbc.org.br) não permite exportar BibTeX em lote. O extrator aceita a URL da pesquisa e extrai metadados automaticamente, percorrendo múltiplas páginas.

2. **SpringerLink** — O CSV exportado da Springer não é compatível com plataformas de revisão. O conversor transforma o CSV no formato BibTeX padrão.

Os arquivos gerados podem ser importados em **Rayyan**, **Covidence**, **Zotero**, **Mendeley** e outras ferramentas.

---

## Estrutura do projeto

```
lit-extract/
├── src/
│   ├── extract.py      # Extrator SBC SOL
│   └── csv2bib.py      # Conversor Springer CSV → BibTeX
├── output/             # Arquivos extraídos (CSV, BIB) — gerado automaticamente
├── data/               # Coloque aqui CSVs de entrada (Springer, etc.)
├── examples/          # Exemplos para teste
│   └── sample_springer.csv
├── requirements.txt
├── README.md
└── LICENSE
```

**Regra:** scripts em `src/`, saídas em `output/`, dados de entrada em `data/`, exemplos em `examples/`.

---

## Instalação

```bash
git clone https://github.com/SEU_USUARIO/lit-extract.git
cd lit-extract
pip install -r requirements.txt
```

**Requisitos:** Python 3.10+, `requests`, `beautifulsoup4` (apenas para o extrator SOL).

---

## Uso

### 1. Extrator SBC SOL

**Passos:**

1. Acesse [sol.sbc.org.br](https://sol.sbc.org.br) e faça sua busca
2. Copie a URL completa da página de resultados
3. Execute (a partir da raiz do projeto):

```bash
python src/extract.py "https://sol.sbc.org.br/busca/index.php/integrada/results?query=acessibilidade"
```

Os arquivos serão salvos em `output/` por padrão.

**Opções:**

| Opção | Descrição |
|-------|-----------|
| `-o, --output` | Nome base dos arquivos (padrão: `sol_resultados`) |
| `--output-dir` | Diretório de saída (padrão: `output/`) |
| `--format` | `csv`, `bib` ou `both` (padrão: `both`) |
| `--max-pages` | Limite de páginas de resultados (padrão: 200) |

**Exemplos:**

```bash
# Exportar em CSV e BibTeX para output/
python src/extract.py "URL_DA_BUSCA"

# Nome customizado
python src/extract.py "URL_DA_BUSCA" -o minha_revisao

# Apenas BibTeX
python src/extract.py "URL_DA_BUSCA" -o acessibilidade --format bib

# Teste rápido: limitar a 3 páginas
python src/extract.py "URL_DA_BUSCA" --max-pages 3
```

---

### 2. Conversor Springer CSV → BibTeX

**Passos:**

1. Na [SpringerLink](https://link.springer.com), faça sua busca e exporte os resultados como **CSV**
2. Coloque o CSV em `data/` (ou use o caminho completo)
3. Execute:

```bash
python src/csv2bib.py data/SearchResults.csv -o output/referencias.bib
```

Se `-o` for omitido, o arquivo será salvo em `output/<nome_do_csv>.bib`.

**Opções:**

| Opção | Descrição |
|-------|-----------|
| `-o, --output` | Arquivo .bib de saída |
| `--output-dir` | Diretório quando -o não especifica caminho (padrão: `output/`) |
| `-d, --delimiter` | Delimitador do CSV (padrão: `,`) |

**Exemplo com arquivo de exemplo:**

```bash
python src/csv2bib.py examples/sample_springer.csv -o output/teste.bib
```

---

## Dicas

- **Execute sempre na raiz do projeto** para que os caminhos relativos (`output/`, `data/`) funcionem.
- **Teste com poucas páginas** antes de rodar extrações grandes: use `--max-pages 3` no extrator SOL.
- **Mantenha o CSV da Springer fechado** (Excel, etc.) ao converter — arquivos abertos podem causar `PermissionError`.
- **Importe em Rayyan/Covidence** usando o arquivo `.bib` gerado; ambos aceitam BibTeX.

---

## Atenção: uso da SBC SOL

A SOL utiliza **Open Journal Systems (OJS)** e, até onde testamos, **não há bloqueador de bots** nas páginas de busca. Mesmo assim:

| Prática | Motivo |
|---------|--------|
| **Não reduzir o intervalo entre requisições** (0,6 s) | Evitar sobrecarga e possível rate limiting |
| **Não alterar o User-Agent** de forma suspeita | Reduzir risco de bloqueio futuro |
| **Monitorar erros** | Se aparecer 403, CAPTCHA ou HTML vazio, pode indicar proteção ativada |

Se a SOL passar a usar Cloudflare, reCAPTCHA ou similar, o extrator pode precisar de ajustes. Abra uma issue se isso ocorrer.

---

## Limitações

### SBC SOL

- **Paginação:** Testado com múltiplas páginas; depende do link "Próximo" no HTML. Mudanças no layout da SOL podem exigir atualização dos seletores.
- **Estrutura OJS:** Usa metatags e classes típicas do OJS; alterações no tema podem afetar a extração.

### SpringerLink

- **Autores:** O CSV concatena autores sem separador. O script usa heurística para dividir; nomes como `AlGhamdi` ou `McDonald` são preservados; casos edge podem precisar de ajuste manual.
- **Content Type:** Tipos não mapeados caem em `@misc`.

---

## Contribuições

Contribuições são bem-vindas. Abra uma issue para reportar bugs ou sugerir melhorias.

---

## Licença

MIT License — veja [LICENSE](LICENSE).
