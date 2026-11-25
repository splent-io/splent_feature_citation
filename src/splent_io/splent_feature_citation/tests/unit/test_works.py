"""How a work is written in each format that cites it (works.py), and the
checks of a reference (references.py)."""

from datetime import date

import pytest

from splent_io.splent_feature_citation.references import (
    InvalidReference,
    clean,
    valid_issn,
)
from splent_io.splent_feature_citation.works import (
    Person,
    Work,
    apa,
    bare_doi,
    bibtex,
    citation_key,
    csl,
    latex,
    ris,
    text,
)

DATASET = Work(
    kind="dataset",
    title="Pizza 100% models_v2 {draft} & more",
    creators=(
        Person("Ada Lovelace", orcid="0000-0002-1825-0097"),
        Person("Roe, Ana B."),
        Person("SPLENT Team", organization=True),
    ),
    year=2026,
    issued=date(2026, 3, 1),
    publisher="hub.example.org",
    version="2",
    doi="10.1234/pizza_v2",
    keywords=("uvl", "pizza"),
)

ARTICLE = Work(
    kind="article",
    title="A language for variability models",
    creators=(Person("Alex Smith", given="Alex", family="Smith"),),
    year=2025,
    container="Journal of Examples",
    volume="225",
    pages="112326",
    issn="0164-1212",
    doi="10.5555/format.2025.2",
)


def test_latex_escapes_what_latex_would_run():
    assert latex("100% a_b & {c} #1 $x ~ ^ \\") == (
        r"100\% a\_b \& \{c\} \#1 \$x \textasciitilde{} \textasciicircum{} \textbackslash{}"
    )
    assert latex("two\nlines") == "two lines"


def test_bibtex_of_a_dataset():
    entry = bibtex(DATASET)

    assert entry.startswith("@dataset{lovelace2026pizza,\n")
    # Braced twice, so a style that lowers a title's case keeps its own.
    assert r"title = {{Pizza 100\% models\_v2 \{draft\} \& more}}," in entry
    assert "author = {Lovelace, Ada and Roe, Ana B. and {SPLENT Team}}," in entry
    assert "  version = {2}," in entry and "  year = {2026}," in entry
    # The DOI bare and verbatim, the URL its address.
    assert "  doi = {10.1234/pizza_v2}," in entry
    assert "  url = {https://doi.org/10.1234/pizza_v2}," in entry
    assert "publisher = {hub.example.org}" in entry
    assert entry.endswith("}\n")


def test_bibtex_of_an_article_and_of_nobody():
    entry = bibtex(ARTICLE)

    assert entry.startswith("@article{smith2025language,")
    assert "journal = {Journal of Examples}" in entry
    assert "issn = {0164-1212}" in entry
    assert "publisher" not in entry
    assert "author = {{Anonymous}}" in bibtex(Work(kind="dataset", title="X"))


def test_ris():
    lines = ris(DATASET).splitlines()

    assert lines[0] == "TY  - DATA"
    assert "AU  - Lovelace, Ada" in lines and "AU  - SPLENT Team" in lines
    assert "DO  - 10.1234/pizza_v2" in lines and "ET  - 2" in lines
    assert "DA  - 2026/03/01/" in lines and "KW  - pizza" in lines
    assert lines[-1] == "ER  -"
    assert ris(ARTICLE).splitlines()[0] == "TY  - JOUR"


def test_apa():
    assert apa(DATASET) == (
        "Lovelace, A., Roe, A. B., & SPLENT Team. (2026). "
        "Pizza 100% models_v2 {draft} & more (Version 2) [Data set]. hub.example.org. "
        "https://doi.org/10.1234/pizza_v2"
    )
    assert apa(ARTICLE) == (
        "Smith, A. (2025). A language for variability models. "
        "Journal of Examples, 225, 112326. "
        "https://doi.org/10.5555/format.2025.2"
    )
    hyphen = Work(kind="article", title="T", creators=(Person("Poe, Jean-Marc"),))
    assert apa(hyphen).startswith("Poe, J.-M. (n.d.).")


def test_text_and_csl():
    assert text(DATASET) == (
        "Ada Lovelace; Roe, Ana B.; SPLENT Team (2026). "
        "Pizza 100% models_v2 {draft} & more (version 2). hub.example.org. "
        "https://doi.org/10.1234/pizza_v2"
    )
    item = csl(DATASET)
    assert item["type"] == "dataset" and item["DOI"] == "10.1234/pizza_v2"
    assert item["author"][0] == {"family": "Lovelace", "given": "Ada"}
    assert item["author"][2] == {"literal": "SPLENT Team"}
    assert item["issued"] == {"date-parts": [[2026, 3, 1]]}
    assert csl(ARTICLE)["type"] == "article-journal"


def test_a_doi_is_kept_bare():
    assert (
        bare_doi("https://doi.org/10.5555/acmehub.2024.1") == "10.5555/acmehub.2024.1"
    )
    assert bare_doi("doi:10.1/x") is None  # a registrant code has 4 to 9 digits
    assert bare_doi("DOI:10.5281/zenodo.123") == "10.5281/zenodo.123"
    assert bare_doi("https://example.org") is None


def test_the_key_of_an_entry_is_ascii():
    work = Work(
        kind="article",
        title="Árboles de decisión",
        creators=(Person("Núñez, Óscar"),),
        year=2020,
    )
    assert citation_key(work) == "nunez2020arboles"


def test_an_issn_holds_its_check_digit():
    assert valid_issn("0164-1212")
    assert valid_issn("2049-3630")
    assert valid_issn("2434-561X")
    assert not valid_issn("0164-1213")
    assert not valid_issn("164-1212")


def test_a_reference_is_cleaned_or_refused():
    cleaned = clean(
        {
            "key": "acmehub",
            "title": "AcmeHub",
            "authors": ["Doe, Jane", {"name": "Example Lab"}],
            "doi": "https://doi.org/10.5555/acmehub.2024.1",
            "issn": "0164-1212",
            "year": 2024,
            "volume": 7,
        }
    )
    assert cleaned["doi"] == "10.5555/acmehub.2024.1"
    assert cleaned["authors"] == [
        {"family": "Doe", "given": "Jane"},
        {"name": "Example Lab"},
    ]
    assert cleaned["volume"] == "7" and cleaned["label"] == "AcmeHub"

    for broken in (
        {"key": "x", "title": "T", "authors": ["A, B"], "doi": "not a doi"},
        {"key": "x", "title": "T", "authors": ["A, B"], "issn": "0164-1213"},
        {"key": "x", "title": "T", "authors": []},
        {"title": "T", "authors": ["A, B"]},
        {"key": "x", "title": "T", "authors": ["A, B"], "kind": "poem"},
    ):
        with pytest.raises(InvalidReference):
            clean(broken)
