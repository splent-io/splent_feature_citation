"""CLI commands contributed by splent_feature_citation.

Exposed under the ``feature:citation`` group::

    splent feature:citation references-load            # CITATION_REFERENCES_FILE
    splent feature:citation references-load refs.toml
"""

import click


@click.command(
    "references-load",
    help=(
        "Load the hub's references, its 'Cite us', from a TOML file (FILE, or "
        "the one CITATION_REFERENCES_FILE names), updating each by its key."
    ),
)
@click.argument("file", required=False)
def references_load(file):
    from splent_io.splent_feature_citation import references

    path = file or references.product_file()
    if not path:
        raise click.UsageError("Give the FILE, or set CITATION_REFERENCES_FILE.")
    try:
        stored = references.load(references.read_file(path))
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(click.style(f"Loaded {len(stored)} references from {path}.", fg="green"))


cli_commands = [references_load]
