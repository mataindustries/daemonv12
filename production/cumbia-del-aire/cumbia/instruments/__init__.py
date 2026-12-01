"""Original instruments for CUMBIA DEL AIRE (plus a bridge to the DaemonV12 Timbre Lab hand skin)."""
from dataclasses import dataclass, field


@dataclass
class Ev:
    """One performed event: onset t and duration dur in seconds, MIDI pitch, velocity 0..1, articulation, options."""
    t: float
    dur: float
    midi: float
    vel: float
    art: str = ''
    p: dict = field(default_factory=dict)
