import os

import pytest


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Rate-limit counters are process-wide; every test starts with empty ones."""
    from app.ratelimit import limiter

    limiter.reset()
    yield
    limiter.reset()


def require_private_corpus() -> None:
    """The profile documents are private and not in the public repo: tests that need them skip on a fresh clone.
    Put your own PDFs in pdfs_corrected/ (see README) to run them."""
    from app.config import get_settings

    if not any(get_settings().docs_path.glob("*.pdf")):
        pytest.skip("private knowledge base (pdfs_corrected/*.pdf) is not present")


@pytest.fixture(scope="session")
def indexed(tmp_path_factory):
    """Ingest the real PDFs into a throwaway local Qdrant so tests never touch the dev index or Qdrant Cloud."""
    require_private_corpus()
    path = tmp_path_factory.mktemp("qdrant")
    os.environ["QDRANT_URL"] = ""
    os.environ["QDRANT_LOCAL_PATH"] = str(path)
    os.environ["QDRANT_COLLECTION"] = "test_profile_kb"

    from app.config import get_settings
    from app.rag import ingest
    from app.rag.store import reset_client_cache

    get_settings.cache_clear()
    reset_client_cache()
    stats = ingest.run(recreate=True)
    yield stats
    reset_client_cache()
