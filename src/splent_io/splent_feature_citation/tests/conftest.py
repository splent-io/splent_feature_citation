import os

import pytest

from splent_framework.fixtures.fixtures import *  # noqa: F401,F403

PASSWORD = "secret-123456"


@pytest.fixture
def storage(tmp_path, monkeypatch, test_app):
    """Point the hub's storage (PROTECTED_UPLOADS_DIR, and HUBFILE_STORAGE_ROOT
    whatever the product sets it to) and the temp folders (UPLOADS_DIR) at
    tmp_path."""
    monkeypatch.setenv("WORKING_DIR", str(tmp_path))
    monkeypatch.setenv("PROTECTED_UPLOADS_DIR", str(tmp_path / "protected"))
    monkeypatch.setenv("UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setitem(
        test_app.config, "HUBFILE_STORAGE_ROOT", str(tmp_path / "protected" / "hubfile")
    )
    return tmp_path


@pytest.fixture
def make_user():
    from splent_io.splent_feature_auth.repositories import UserRepository

    def _make(email="ada@example.com"):
        return UserRepository().create(email=email, password=PASSWORD, active=True)

    return _make


@pytest.fixture
def login(test_client):
    """Sign the test client in with email and password."""

    def _login(email="ada@example.com"):
        test_client.post("/login", data={"email": email, "password": PASSWORD})

    return _login


@pytest.fixture
def make_dataset():
    """A dataset with its metadata and an author (call inside an app
    context). ``doi=None`` gives a draft."""
    from splent_framework.db import db
    from splent_io.splent_feature_dataset.models import (
        Author,
        DataSet,
        DSMetaData,
        PublicationType,
    )

    def _make(user, doi="10.1234/test1", title="Test dataset", origin=None, **meta):
        ds_meta = DSMetaData(
            title=title,
            description=meta.pop("description", "<p>A <b>test</b> dataset</p>"),
            publication_type=meta.pop(
                "publication_type", PublicationType.JOURNAL_ARTICLE
            ),
            dataset_doi=doi,
            tags=meta.pop("tags", "uvl, test"),
            **meta,
        )
        db.session.add(ds_meta)
        db.session.flush()
        db.session.add(
            Author(
                name="Ada Lovelace",
                affiliation="Analytical Engine",
                orcid="0000-0002-1825-0097",
                ds_meta_data_id=ds_meta.id,
            )
        )
        dataset = DataSet(
            user_id=user.id,
            ds_meta_data_id=ds_meta.id,
            dataset_origin_id=origin.id if origin else None,
            dataset_version=(origin.dataset_version + 1) if origin else 1,
        )
        db.session.add(dataset)
        db.session.commit()
        return dataset

    return _make


@pytest.fixture
def make_hubfile(storage):
    """Write a file into the dataset's storage and register it."""
    from splent_framework.db import db
    from splent_io.splent_feature_hubfile.services import HubfileService

    def _make(dataset, name="model.uvl", content="features\n    Root\n"):
        from splent_io.splent_feature_hubfile.storage import dataset_dir

        folder = os.path.join(dataset_dir(dataset.user_id, dataset.id), "uvl")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        with open(path, "w") as f:
            f.write(content)
        hubfile = HubfileService().create_from_file(dataset.id, path)
        db.session.commit()
        return hubfile

    return _make


#: The two references uvlhub's "Cite us" lists, as a product's file holds them.
REFERENCES = [
    {
        "key": "uvlhub",
        "label": "UVLHub",
        "title": "UVLHub: A feature model data repository using UVL and Open Science principles",
        "authors": [
            "Romero-Organvidez, David",
            "Galindo, José A.",
            "Sundermann, Chico",
            "Horcas, Jose-Miguel",
            "Benavides, David",
        ],
        "container": "Journal of Systems and Software",
        "pages": "112150",
        "year": 2024,
        "issn": "0164-1212",
        "doi": "https://doi.org/10.1016/j.jss.2024.112150",
        "url": "https://www.sciencedirect.com/science/article/pii/S016412122400195X",
        "keywords": ["Feature models", "Software product line"],
    },
    {
        "key": "uvl",
        "label": "UVL",
        "title": "UVL: Feature modelling with the Universal Variability Language",
        "authors": ["Benavides, David", "Thüm, Thomas"],
        "container": "Journal of Systems and Software",
        "volume": 225,
        "pages": "112326",
        "year": 2025,
        "issn": "0164-1212",
        "doi": "10.1016/j.jss.2024.112326",
    },
]
