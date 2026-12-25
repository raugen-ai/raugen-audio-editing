"""raugen-audio-editing desktop studio and audio library.

Importing this package does not start the desktop window.
"""

from raugen_audio_editing.engine import (
    AUDIO_EXTS,
    Engine,
    TARGET_FORMATS,
    VIDEO_EXTS,
    apply_fades,
    convert_file,
    decode_file,
    export_audio,
    export_regions,
    normalize,
    open_into,
    read_wav,
    render,
    trim_to_selection,
    write_wav,
)
from raugen_audio_editing.model import Project, Range, StudioError

__version__ = "0.1.0"

__all__ = [
    "AUDIO_EXTS",
    "Engine",
    "TARGET_FORMATS",
    "VIDEO_EXTS",
    "Project",
    "Range",
    "StudioError",
    "apply_fades",
    "convert_file",
    "decode_file",
    "export_audio",
    "export_regions",
    "normalize",
    "open_into",
    "read_wav",
    "render",
    "trim_to_selection",
    "write_wav",
]
