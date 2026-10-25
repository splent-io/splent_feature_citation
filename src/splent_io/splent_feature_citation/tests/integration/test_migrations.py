"""citation0001_references against the real database, which the tests
build from the models: the table goes and comes back."""

import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext

from splent_framework.db import db
from splent_io import splent_feature_citation

VERSIONS = Path(splent_feature_citation.__file__).parent / "migrations" / "versions"


def _script(filename):
    spec = importlib.util.spec_from_file_location(filename[:-3], VERSIONS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REVISION = _script("citation0001_references.py")


def _run(step):
    with db.engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            step()


def _has_table():
    return sa.inspect(db.engine).has_table("citation_reference")


def test_it_is_the_first_revision():
    assert (REVISION.revision, REVISION.down_revision) == (
        "citation0001_references",
        None,
    )


def test_down_and_up(test_client):
    with test_client.application.app_context():
        assert _has_table()
        _run(REVISION.upgrade)  # a database that has it already
        assert _has_table()

        _run(REVISION.downgrade)
        assert not _has_table()
        _run(REVISION.downgrade)  # and one without it

        _run(REVISION.upgrade)
        unique = sa.inspect(db.engine).get_unique_constraints("citation_reference")
        assert [u["column_names"] for u in unique] == [["key"]]
