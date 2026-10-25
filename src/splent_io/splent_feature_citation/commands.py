"""
CLI commands contributed by splent_feature_citation.

These commands are auto-discovered by the framework and exposed in the
SPLENT CLI under the ``feature:citation`` group.

Usage::

    splent feature:citation hello
"""

import click


@click.command("hello")
def hello():
    """An example command. Replace it with your own."""
    click.echo("  Hello from splent_feature_citation!")


cli_commands = [hello]
