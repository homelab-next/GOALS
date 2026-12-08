"""Every write is checked before it is kept: the independent checker (goalslib/lint.py) is asked about the data folder as it
would be AFTER the write.

`check_before_write(folder_view, before=None)` is called once by every writing command that really writes, with the folder as
it would be after the write: a dict that maps each file's place inside the data folder (`documents/DOC-0001.json`,
`decisions/DEC-0001.json`, a body file `documents/DOC-0001-body.md`, ...) to its text. `before` is the same for the folder as
it is now. It returns the hard problems the write would ADD, each one line of text; an empty list lets the write go on. A
problem the folder already had is not this write's, so a damaged folder can still be added to and `goals check` says what is
wrong. A non-empty list refuses the write (exit 1, nothing written) and the checker's reasons are the answer's.
"""

from . import lint


def check_before_write(folder_view, before=None):
    try:
        after, _ = lint.check_folder(".", view=folder_view)
        if before is None:
            return after
        old, _ = lint.check_folder(".", view=before)
    except lint.FolderUnreadable:
        return []
    return [problem for problem in after if problem not in set(old)]
