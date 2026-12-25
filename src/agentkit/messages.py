"""What travels between a channel and the app. No channel's own format gets past its adapter."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Inbound:
    id: str                      # the channel's own id: the repeat guard
    sender: str                  # an address, "<channel>:<who>", such as "console:ravi"
    kind: str                    # text | voice | tap | photo | document | other
    text: str = ""               # words, the words under a photo, or the tapped button's id
    media: str | None = None     # where the channel keeps the photo or the voice note
    heard: bool = False          # its words come from a voice note


@dataclass(frozen=True)
class Button:
    """Only ever a shortcut. Words always work."""
    id: str                      # yes:<draft> or no:<draft>
    title: str


@dataclass(frozen=True)
class Outbound:
    to: str                      # an address; its prefix picks the channel
    text: str
    english: bool = True         # written by code, so translate it when sending. False: already in their language
    buttons: tuple[Button, ...] = ()
    about: dict = field(default_factory=dict)   # {"complaint": 7}: read when they answer; never sent


@dataclass(frozen=True)
class Receipt:
    """What a channel said when we sent. unknown: it may have gone, so it is never sent again."""
    state: str                   # accepted | retry | failed | unknown
    id: str | None = None
    error: str | None = None
