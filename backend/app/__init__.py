import os

# On read-only serverless filesystems (Vercel), the Hugging Face downloader used by fastembed must keep
# its cache and lock files in a writable place. Point it under MODEL_CACHE_DIR before anything imports it.
_cache = os.environ.get("MODEL_CACHE_DIR")
if _cache:
    os.environ.setdefault("HF_HOME", os.path.join(_cache, "hf"))
    os.environ.setdefault("XDG_CACHE_HOME", _cache)
