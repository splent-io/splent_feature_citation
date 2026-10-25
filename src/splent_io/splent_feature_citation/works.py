"""What is cited, and how it is written: BibTeX, RIS, APA, plain text and
CSL-JSON (CT-1, CT-2).

A Work is anything the hub lets a reader cite: a dataset (record.py builds
its Work from the dataset) or a reference of the hub's own "Cite us"
(references.py, an article in uvlhub). Each format writes a Work, so a
dataset and a paper are cited alike, and every format of one dataset says
the same authors, year, version and DOI.

- A DOI is written bare (``10.1016/j.jss.2024.112150``) where a format has
  a field for it, and as its doi.org address where it is a link.
- BibTeX escapes what LaTeX would read as a command (``& % $ # _ { } ~ ^
  \\``), so a title with a percentage or an underscore compiles, and a
  name is "Family, Given" when its parts are known. The DOI and the URL
  are verbatim, as biblatex reads them.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Person:
    """An author: the name as credited, and its parts when known."""

    name: str
    given: str | None = None
    family: str | None = None
    orcid: str | None = None
    affiliation: str | None = None
    #: A group, a project or an institution: a name with no parts.
    organization: bool = False

    def parts(self) -> tuple[str | None, str]:
        """(given, family): the parts known, else read from the name, as
        "Family, Given" or "Given Family". A single word is a family name,
        and an organisation's name is one whole."""
        if self.family:
            return self.given, self.family
        if self.organization:
            return None, " ".join(self.name.split())
        name = " ".join(self.name.split())
        if "," in name:
            family, _, given = name.partition(",")
            return given.strip() or None, family.strip()
        given, _, family = name.rpartition(" ")
        return (given or None), family


@dataclass(frozen=True)
class Work:
    """What a citation says of a work, in every format."""

    kind: str  # "dataset" or "article"
    title: str
    creators: tuple[Person, ...] = ()
    year: int | None = None
    issued: date | None = None
    publisher: str | None = None
    container: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    version: str | None = None
    doi: str | None = None
    url: str | None = None
    issn: str | None = None
    keywords: tuple[str, ...] = ()
    abstract: str | None = None
    key: str = "work"
    #: Who the work names when it names nobody (an anonymous dataset).
    anonymous: bool = field(default=False)


DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", re.IGNORECASE)
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")


def bare_doi(raw: str | None) -> str | None:
    """A DOI without its doi.org address or ``doi:`` prefix, or None for
    what is no DOI."""
    doi = DOI_PREFIX.sub("", (raw or "").strip())
    return doi if DOI_PATTERN.match(doi) else None


def doi_url(doi: str | None) -> str | None:
    return f"https://doi.org/{doi}" if doi else None


# ── BibTeX ───────────────────────────────────────────────────────────────────

_LATEX = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def latex(text: str | None) -> str:
    """``text`` as BibTeX reads it literally, on one line."""
    flat = " ".join((text or "").split())
    return "".join(_LATEX.get(char, char) for char in flat)


def bibtex_name(person: Person) -> str:
    given, family = person.parts()
    if not given:
        # An organisation, or a single name: braced, so BibTeX never splits it.
        return "{" + latex(person.name) + "}"
    return f"{latex(family)}, {latex(given)}"


def citation_key(work: Work) -> str:
    """The key of an entry: the first author's family name, the year and
    the first word of the title, in ASCII (romero2024uvlhub)."""
    family = work.creators[0].parts()[1] if work.creators else "anonymous"
    word = next((w for w in re.findall(r"\w+", work.title or "") if len(w) > 3), "")
    raw = f"{family}{work.year or ''}{word}"
    ascii_ = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]", "", ascii_).lower() or work.key


def bibtex(work: Work) -> str:
    entry = "dataset" if work.kind == "dataset" else "article"
    authors = " and ".join(bibtex_name(p) for p in work.creators) or "{Anonymous}"
    fields = [
        ("title", "{" + latex(work.title) + "}"),
        ("author", authors),
        ("journal", latex(work.container)),
        ("volume", latex(work.volume)),
        ("number", latex(work.issue)),
        ("pages", latex(work.pages)),
        ("year", str(work.year) if work.year else None),
        ("publisher", latex(work.publisher) if work.kind == "dataset" else None),
        ("version", latex(work.version)),
        ("issn", work.issn),
        # Verbatim fields to biblatex, as BibTeX's url package reads them.
        ("doi", work.doi),
        ("url", work.url or doi_url(work.doi)),
        ("keywords", latex(", ".join(work.keywords))),
    ]
    lines = [f"@{entry}{{{citation_key(work)},"]
    lines += [f"  {name} = {{{value}}}," for name, value in fields if value]
    return "\n".join(lines) + "\n}\n"


# ── RIS ──────────────────────────────────────────────────────────────────────


def ris(work: Work) -> str:
    def name(person):
        given, family = person.parts()
        return f"{family}, {given}" if given else person.name

    lines = [("TY", "DATA" if work.kind == "dataset" else "JOUR"), ("TI", work.title)]
    lines += [("AU", name(person)) for person in work.creators]
    lines += [
        ("JO", work.container),
        ("VL", work.volume),
        ("IS", work.issue),
        ("SP", work.pages),
        ("PY", str(work.year) if work.year else None),
        ("DA", work.issued.strftime("%Y/%m/%d/") if work.issued else None),
        ("PB", work.publisher if work.kind == "dataset" else None),
        ("ET", work.version),
        ("SN", work.issn),
        ("DO", work.doi),
        ("UR", work.url or doi_url(work.doi)),
    ]
    lines += [("KW", keyword) for keyword in work.keywords]
    lines.append(("ER", ""))
    return (
        "\n".join(
            f"{tag}  - {value}".rstrip() for tag, value in lines if value is not None
        )
        + "\n"
    )


# ── APA and plain text ───────────────────────────────────────────────────────


def _initials(given: str | None) -> str:
    if not given:
        return ""
    parts = re.split(r"(\s+|-)", given.strip())
    out = []
    for part in parts:
        if part.strip() and part != "-":
            out.append(part[0].upper() + ".")
        elif part == "-":
            out.append("-")
        elif out and out[-1] != "-":
            out.append(" ")
    return "".join(out).strip()


def _apa_author(person: Person) -> str:
    given, family = person.parts()
    initials = _initials(given)
    return f"{family}, {initials}" if initials else family


def _apa_authors(work: Work) -> str:
    names = [_apa_author(p) for p in work.creators]
    if not names:
        return "Anonymous."
    if len(names) == 1:
        joined = names[0]
    elif len(names) <= 20:
        joined = ", ".join(names[:-1]) + ", & " + names[-1]
    else:  # APA 7: the first nineteen, an ellipsis and the last.
        joined = ", ".join(names[:19]) + ", . . . " + names[-1]
    return joined if joined.endswith(".") else joined + "."


def apa(work: Work) -> str:
    """APA 7: a dataset as "(Version N) [Data set]. Publisher.", an article
    with its journal, volume and pages."""
    year = f"({work.year})." if work.year else "(n.d.)."
    title = (work.title or "").strip().rstrip(".")
    if work.kind == "dataset":
        version = f" (Version {work.version})" if work.version else ""
        middle = f"{title}{version} [Data set]."
        if work.publisher:
            middle += f" {work.publisher}."
    else:
        middle = f"{title}."
        source = work.container or ""
        if work.volume:
            source += f", {work.volume}"
            if work.issue:
                source += f"({work.issue})"
        if work.pages:
            source += f", {work.pages}"
        if source:
            middle += f" {source}."
    link = doi_url(work.doi) or work.url or ""
    return " ".join(part for part in (_apa_authors(work), year, middle, link) if part)


def text(work: Work) -> str:
    """How to cite it in a sentence: its authors (or Anonymous), year,
    title, publisher or journal, and its DOI, the line a tombstone keeps."""
    names = "; ".join(p.name for p in work.creators) or "Anonymous"
    where = work.publisher if work.kind == "dataset" else work.container
    parts = [f"{names} ({work.year})." if work.year else f"{names}.", f"{work.title}."]
    if work.version and work.kind == "dataset":
        parts[-1] = f"{work.title} (version {work.version})."
    if where:
        parts.append(f"{where}.")
    if work.kind != "dataset" and work.issn:
        parts.append(f"ISSN {work.issn}.")
    link = doi_url(work.doi) or work.url
    if link:
        parts.append(link)
    return " ".join(parts)


# ── CSL-JSON ─────────────────────────────────────────────────────────────────


def csl(work: Work) -> dict:
    """The work as CSL-JSON, which reference managers and citeproc read."""

    def author(person):
        given, family = person.parts()
        if not given:
            return {"literal": person.name}
        return {"family": family, "given": given}

    item = {
        "id": citation_key(work),
        "type": "dataset" if work.kind == "dataset" else "article-journal",
        "title": work.title,
        "author": [author(p) for p in work.creators],
        "container-title": work.container,
        "volume": work.volume,
        "issue": work.issue,
        "page": work.pages,
        "publisher": work.publisher if work.kind == "dataset" else None,
        "version": work.version,
        "ISSN": work.issn,
        "DOI": work.doi,
        "URL": work.url or doi_url(work.doi),
        "keyword": ", ".join(work.keywords) or None,
    }
    if work.issued:
        item["issued"] = {
            "date-parts": [[work.issued.year, work.issued.month, work.issued.day]]
        }
    elif work.year:
        item["issued"] = {"date-parts": [[work.year]]}
    return {key: value for key, value in item.items() if value not in (None, [], "")}
