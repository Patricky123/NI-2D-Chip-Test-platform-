"""Read the two measurement tables from a TOML recipe."""
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


def load_recipe(path):
    with path.open("rb") as stream:
        return tomllib.load(stream)
