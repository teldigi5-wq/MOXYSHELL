"""Display-only escaping for virtual terminal text.

Trusted terminal styling is added after this transformation. Stored and
programmatic command data must not be passed through this helper.
"""

_BIDI = (0x061c, 0x200e, 0x200f, *range(0x202a, 0x202f),
         *range(0x2066, 0x206a))
_CONTROLS = (*range(32), *range(127, 160), *_BIDI,
             0x2028, 0x2029, *range(0xd800, 0xe000))
_SINGLE_LINE = {
    code: f"\\x{code:02x}" if code < 256 else f"\\u{code:04x}"
    for code in _CONTROLS
}
_MULTILINE = {code: value for code, value in _SINGLE_LINE.items()
              if code not in (9, 10)}


def safe_terminal_text(text, *, single_line=False):
    """Escape control characters; allow LF and tab only in multiline output."""
    return str(text).translate(_SINGLE_LINE if single_line else _MULTILINE)
