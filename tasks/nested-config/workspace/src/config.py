def get_path(data, path, default=None):
    """Read a dotted path. This implementation is incomplete."""
    return data.get(path, default) if isinstance(data, dict) else default
