"""The vendored spine of the phase-document contract (family contract part 17, revision 4): HUB's `phasedoc.py`, `records.py` and
`inputs.py`, with the four small parts they stand on (`canon.py`, `text.py`, `danger.py`, `registry.py`) and the registry data,
copied byte for byte. Every import in them is relative, so no import path had to change. `tests/test_spine.py` holds each file
equal to HUB's where HUB sits beside this repository.

`REGISTRY` is HUB's registry as it is packaged: it lists the records GOALS and EVAL write and the item kinds `goal`, `line` and `authority`.
Nothing is added here and nothing global is patched. Code that reads documents hands the registry on (`registry=REGISTRY`).
"""

from . import registry

REGISTRY = registry.load()
