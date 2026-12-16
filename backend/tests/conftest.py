import pytest


@pytest.fixture(autouse=True)
def clear_in_memory_caches():
    """Module-level LRU caches would otherwise leak between tests that reuse cache keys."""
    from app.api import analytics, fortyguard, health
    health._ready_cache.update(at=0.0, body=None, code=200)
    fortyguard._compact_cache.clear()
    fortyguard._tiles_limit._hits.clear()
    analytics._analysis_cache.clear()
    yield
