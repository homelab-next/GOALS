"""The registry: every module of the family, read from hublib/data/registry.toml (contract part 18 will extend it)."""

import re
import tomllib
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "registry.toml"
TOKEN = re.compile(r"[a-z][a-z0-9]{1,15}")
SHARED = ("library-answer/1", "library-catalogue/1", "library-describe/1")
KEYS = ("token", "aliases", "name", "package", "command", "language", "status", "title", "kinds", "schemas")
OPTIONAL = ("citable",)                    # the lists of a record whose rows may be cited: [{schema, list, id}] (17.4)


class Registry:
    def __init__(self, modules):
        self.modules = {m["token"]: m for m in modules}
        self.alias = {}
        for m in modules:
            for word in (m["token"], *m["aliases"]):
                if word in self.alias:
                    raise ValueError(f"the name {word} is held by two modules")
                self.alias[word] = m["token"]

    def find(self, word):
        """The module a token or an alias names (an alias is read as the same module), else None."""
        token = self.alias.get(word) if isinstance(word, str) else None
        return self.modules.get(token)

    def table(self):
        """The registry as the data a checker reads: {"module": [one table per module]} (kinds as a table of shapes)."""
        return {"module": [dict(m) for m in self.modules.values()]}

    def tokens(self):
        return sorted(self.modules)

    def id_shape(self, token, kind):
        """The compiled pattern of the IDs of a kind of a module, or None where it is not known."""
        module = self.find(token)
        shape = module["kinds"].get(kind) if module and isinstance(kind, str) else None
        return re.compile(shape) if shape else None

    def citable(self, schema):
        """[(list key, id key)] of the lists of a record of this schema whose rows a cause or a `rests_on` may cite (17.4); [] where none."""
        return [(row["list"], row["id"]) for m in self.modules.values() for row in m.get("citable", []) if row["schema"] == schema]

    def schemas(self):
        """Every schema the registry lists: the shared ones and those each module writes."""
        return sorted({*SHARED, *(s for m in self.modules.values() for s in m["schemas"])})

    def with_module(self, module):
        return Registry([*self.modules.values(), module])


def listed(module):
    """A module as it is printed: its kinds as rows {kind, shape}, so that a kind's name is never a key."""
    return {**module, "kinds": [{"kind": kind, "shape": shape} for kind, shape in module["kinds"].items()]}


def _module(row):
    got = {key: row[key] for key in KEYS}
    got.update({key: row[key] for key in OPTIONAL if key in row})
    if not TOKEN.fullmatch(got["token"]):
        raise ValueError(f"not a token: {got['token']}")
    return got


def load(path=DATA):
    with open(path, "rb") as handle:
        return Registry([_module(row) for row in tomllib.load(handle)["module"]])


_default = None


def default():
    global _default
    if _default is None:
        _default = load()
    return _default
