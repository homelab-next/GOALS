"""The one place an independent checker is wired in (a later step).

`check_before_write(folder_view)` is called once by every write command, with the data folder as it would be AFTER the write:
`folder_view` is a dict that maps each file's place inside the data folder (`documents/DOC-0001.json`, `decisions/DEC-0001.json`,
a body file `documents/DOC-0001-body.md`, and so on, with `/`) to its text. It returns a list of problems, each one line of
text; an empty list lets the write go on. A non-empty list refuses the write (exit 1, nothing written) and the problems are
shown. Today it returns no problem.
"""


def check_before_write(folder_view):
    return []
