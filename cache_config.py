"""Flask-caching setup — imported once, shared across all modules."""
from flask_caching import Cache

cache = Cache(config={
    "CACHE_TYPE": "filesystem",
    "CACHE_DIR": ".cache",
    "CACHE_DEFAULT_TIMEOUT": 3600,
})
