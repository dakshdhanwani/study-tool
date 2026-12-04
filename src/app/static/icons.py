"""
Lucide icon paths rendered as CSS masks so they inherit the text color.
"""
from __future__ import annotations

from urllib.parse import quote

import streamlit as st

# lucide.dev — MIT. Paths copied verbatim from the published SVGs.
_PATHS: dict[str, str] = {
    "message-square":  '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "messages-square": '<path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4c0-1.1.9-2 2-2h8a2 2 0 0 1 2 2z"/><path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"/>',
    "file-text":       '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "bookmark":        '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
    "clipboard-list":  '<rect x="8" y="2" width="8" height="4" rx="1" ry="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11h4"/><path d="M12 16h4"/><path d="M8 11h.01"/><path d="M8 16h.01"/>',
    "plus":            '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "pin":             '<line x1="12" x2="12" y1="17" y2="22"/><path d="M5 17h14v-1.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V6h1a2 2 0 0 0 0-4H8a2 2 0 0 0 0 4h1v4.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24Z"/>',
    "heart":           '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    "arrow-up":        '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
    "arrow-up-right":  '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>',
    "arrow-left-right":'<path d="M8 3 4 7l4 4"/><path d="M4 7h16"/><path d="m16 21 4-4-4-4"/><path d="M20 17H4"/>',
    "check":           '<path d="M20 6 9 17l-5-5"/>',
    "check-circle":    '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    "alert-triangle":  '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "trash-2":         '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    "search":          '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "send":            '<path d="m22 2-7 20-4-9-9-4 20-7z"/><path d="M22 2 11 13"/>',
    "settings":        '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "key":             '<path d="m21 2-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0 3 3L22 7l-3-3m-3.5 3.5L19 4"/>',
    "menu":            '<line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="6" y2="6"/><line x1="4" x2="20" y1="18" y2="18"/>',
    "x":               '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    "edit-2":          '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>',
    "image":           '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
    "panel-left":      '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',
    "folder":          '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
    "layers":          '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/>',
    "sparkles":        '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/>',
    "quote":           '<path d="M3 21c3 0 7-1 7-8V5c0-1.25-.756-2.017-2-2H4c-1.25 0-2 .75-2 1.972V11c0 1.25.75 2 2 2 1 0 1 0 1 1v1c0 1-1 2-2 2s-1 .008-1 1.031V20c0 1 0 1 1 1z"/><path d="M15 21c3 0 7-1 7-8V5c0-1.25-.757-2.017-2-2h-4c-1.25 0-2 .75-2 1.972V11c0 1.25.75 2 2 2h.75c0 2.25.25 4-2.75 4v3c0 1 0 1 1 1z"/>',
    "list":            '<line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/>',
    "book-open":       '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "pen-tool":        '<path d="m12 19 7-7 3 3-7 7-3-3z"/><path d="m18 13-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="m2 2 7.586 7.586"/><circle cx="11" cy="11" r="2"/>',
    "presentation":    '<path d="M2 3h20"/><path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3"/><path d="m7 21 5-5 5 5"/>',
    "arrow-left":      '<path d="m12 19-7-7 7-7"/><path d="M5 12h14"/>',
    "arrow-right":     '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "clock":           '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "upload":          '<path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/><path d="M12 15V4m-4 4 4-4 4 4"/>',
    "lightbulb":       '<path d="M9 18h6m-5 3h4M8 14a6 6 0 1 1 8 0c-.7.6-1 1-1 2H9c0-1-.3-1.4-1-2z"/>',
    "circle-help":     '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 1 1 5.1 2c-1 .8-2.2 1.3-2.2 3m0 3h.01"/>',
}


def _mask(path: str, stroke: float) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="none" stroke="black" stroke-width="{stroke}" '
        f'stroke-linecap="round" stroke-linejoin="round">{path}</svg>'
    )
    return f'url(data:image/svg+xml,{quote(svg, safe="")})'


def outline_control(name: str, key: str):
    """Style a native Streamlit control without changing its label or focus behavior."""
    return st.container(key=f"tc-outline-{name}__{key}")


def outline_button(label: str, name: str, *, key: str, **options) -> bool:
    with outline_control(name, key):
        return st.button(label, key=key, **options)


def outline_styles() -> str:
    return "\n".join(
        f'[class*="st-key-tc-outline-{name}__"] {{--tc-control-icon:{_mask(path, 1.75)};}}'
        for name, path in _PATHS.items()
    )


def icon(name: str, size: int = 16, stroke: float = 1.75, cls: str = "") -> str:
    """Return a decorative CSS mask for the named Lucide icon.

    Parameters
    ----------
    name:   Icon name (kebab-case).  Falls back to a question-mark glyph if
            the name is unknown so missing icons stay visible.
    size:   Pixel size — applied to both width and height.
    stroke: Stroke width.  Lucide's canonical default is 2; 1.75 reads a bit
            lighter and matches shadcn examples.
    cls:    Extra CSS class(es) to attach.
    """
    path = _PATHS.get(name)
    if path is None:
        return f"<span style='opacity:.5'>?{name}?</span>"
    return (
        f'<span class="tc-icon {cls}" aria-hidden="true" style="'
        f'--tc-icon-size:{size}px;--tc-icon-mask:{_mask(path, stroke)}"></span>'
    )


def labeled(name: str, label: str, size: int = 16, gap: int = 8) -> str:
    """Icon followed by a text label, horizontally centered."""
    return (
        f'<span style="display:inline-flex;align-items:center;gap:{gap}px">'
        f'{icon(name, size=size)}<span>{label}</span></span>'
    )
