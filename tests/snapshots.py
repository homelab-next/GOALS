"""Catalogue snapshots (library-catalogue/1) for the tests: valid, with the hash that recomputes."""

from goalslib.canon import sha256


def doc(library="hunt", version="1.0.0", items=(("T1000", "11" * 32),), **over):
    found = {"schema": "library-catalogue/1", "library": library, "version": version,
             "items": [{"id": i, "kind": "technique", "title": i, "sections": [], "status": "drafted", "sha256": s}
                       for i, s in items], "vocab": {}}
    found.update(over)
    found["content_sha256"] = sha256({k: v for k, v in found.items() if k != "content_sha256"})
    return found
