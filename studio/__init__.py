"""The window of Tubesmith as state and actions, without any drawing. See base.py."""
from .base import Studio as Base
from .dialogs import Dialogs
from .editor import Editor
from .effects import Effects


class Studio(Editor, Effects, Dialogs, Base):
    """The complete window."""


__all__ = ["Studio"]
