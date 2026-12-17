"""Load a project's family.toml over the kit's defaults."""
import datetime
import os
try:
    import tomllib
except ImportError:  # Python < 3.11, e.g. the python3 that ships with macOS
    from ._vendor import tomli as tomllib

KIT = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = os.path.join(KIT, "defaults.toml")
CONFIG_NAME = "family.toml"


class ConfigError(SystemExit):
    pass


def find_project(start=None):
    """The nearest folder at or above `start` that holds a family.toml.

    FHK_PROJECT overrides the search, so the kit can be driven from anywhere.
    """
    env = os.environ.get("FHK_PROJECT")
    if env:
        path = os.path.abspath(os.path.expanduser(env))
        if not os.path.exists(os.path.join(path, CONFIG_NAME)):
            raise ConfigError(f"FHK_PROJECT={env} has no {CONFIG_NAME}")
        return path
    cur = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.exists(os.path.join(cur, CONFIG_NAME)):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            raise ConfigError(
                f"no {CONFIG_NAME} here or in any parent folder.\n"
                "Run this inside a project, or create one with:  fhk init <folder>")
        cur = parent


def _merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class Config:
    def __init__(self, project):
        self.project = project
        with open(DEFAULTS, "rb") as f:
            base = tomllib.load(f)
        path = os.path.join(project, CONFIG_NAME)
        try:
            with open(path, "rb") as f:
                user = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{path}: {e}")
        self.data = _merge(base, user)

    def __getitem__(self, key):
        return self.data[key]

    def get(self, key, default=None):
        return self.data.get(key, default)

    # ── paths ──────────────────────────────────────────────────────────────
    @property
    def db_path(self):
        p = os.path.expanduser(self["tree"]["database"])
        return p if os.path.isabs(p) else os.path.join(self.project, p)

    @property
    def site_dir(self):
        return os.path.join(self.project, "site")

    @property
    def page(self):
        return os.path.join(self.site_dir, "index.html")

    @property
    def ruled_out_page(self):
        return os.path.join(self.site_dir, "ruled-out.html")

    @property
    def compiled(self):
        return str(self["site"].get("compiled") or datetime.date.today().year)


def load(start=None):
    return Config(find_project(start))
