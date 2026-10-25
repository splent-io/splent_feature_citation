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
        Person("Galindo, José A."),
        Person("SPLENT Team", organization=True),
    ),
    year=2026,
    issued=date(2026, 3, 1),
    publisher="uvlhub.io",
    version="2",
    doi="10.1234/pizza_v2",
    keywords=("uvl", "pizza"),
)

ARTICLE = Work(
    kind="article",
    title="UVL: Feature modelling with the Universal Variability Language",
    creators=(Person("David Benavides", given="David", family="Benavides"),),
    year=2025,
    container="Journal of Systems and Software",
    volume="225",
    pages="112326",
    issn="0164-1212",
    doi="10.1016/j.jss.2024.112326",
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
    assert "author = {Lovelace, Ada and Galindo, José A. and {SPLENT Team}}," in entry
    assert "  version = {2}," in entry and "  year = {2026}," in entry
    # The DOI bare and verbatim, the URL its address.
    assert "  doi = {10.1234/pizza_v2}," in entry
    assert "  url = {https://doi.org/10.1234/pizza_v2}," in entry
    assert "publisher = {uvlhub.io}" in entry
    assert entry.endswith("}\n")


def test_bibtex_of_an_article_and_of_nobody():
    entry = bibtex(ARTICLE)

    assert entry.startswith("@article{benavides2025feature,")
    assert "journal = {Journal of Systems and Software}" in entry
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
        "Lovelace, A., Galindo, J. A., & SPLENT Team. (2026). "
        "Pizza 100% models_v2 {draft} & more (Version 2) [Data set]. uvlhub.io. "
        "https://doi.org/10.1234/pizza_v2"
    )
    assert apa(ARTICLE) == (
        "Benavides, D. (2025). UVL: Feature modelling with the Universal "
        "Variability Language. Journal of Systems and Software, 225, 112326. "
        "https://doi.org/10.1016/j.jss.2024.112326"
    )
    hyphen = Work(kind="article", title="T", creators=(Person("Horcas, Jose-Miguel"),))
    assert apa(hyphen).startswith("Horcas, J.-M. (n.d.).")


def test_text_and_csl():
    assert text(DATASET) == (
        "Ada Lovelace; Galindo, José A.; SPLENT Team (2026). "
        "Pizza 100% models_v2 {draft} & more (version 2). uvlhub.io. "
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
        bare_doi("https://doi.org/10.1016/j.jss.2024.112150")
        == "10.1016/j.jss.2024.112150"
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
            "key": "uvlhub",
            "title": "UVLHub",
            "authors": ["Romero-Organvidez, David", {"name": "DiversoLab"}],
            "doi": "https://doi.org/10.1016/j.jss.2024.112150",
            "issn": "0164-1212",
            "year": 2024,
            "volume": 7,
        }
    )
    assert cleaned["doi"] == "10.1016/j.jss.2024.112150"
    assert cleaned["authors"] == [
        {"family": "Romero-Organvidez", "given": "David"},
        {"name": "DiversoLab"},
    ]
    assert cleaned["volume"] == "7" and cleaned["label"] == "UVLHub"

    for broken in (
        {"key": "x", "title": "T", "authors": ["A, B"], "doi": "not a doi"},
        {"key": "x", "title": "T", "authors": ["A, B"], "issn": "0164-1213"},
        {"key": "x", "title": "T", "authors": []},
        {"title": "T", "authors": ["A, B"]},
        {"key": "x", "title": "T", "authors": ["A, B"], "kind": "poem"},
    ):
        with pytest.raises(InvalidReference):
            clean(broken)
