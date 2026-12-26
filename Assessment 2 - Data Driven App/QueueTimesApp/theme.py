import ctypes
import os
import sys
import tkinter.font as tkfont

# Use the same ink and paper colours on all four pages.
PAGE_BG = "#FFF4DF"
CARD_BG = "#FFFBF2"
CARD_HOVER = "#FCECD0"
INK = "#2E2A44"
INK_MUTED = "#554F73"
SKY_BG = "#9ED8F5"

CTA_PRIMARY = "#FF6B5E"
CTA_ACTIVE = "#FFC94A"
CTA_ALT = "#B9A6F0"
FOCUS_RING = "#6538A8"

WAIT_SHORT = "#7ED6A8"
WAIT_OPEN = "#FFC94A"
WAIT_BUSY = "#FFA977"
WAIT_PEAK = "#FF6B5E"
WAIT_CLOSED = "#B7B3C7"

# The ride cards and the Help key share these colours, labels and faces.
WAIT_TIERS = {
    "short": (WAIT_SHORT, "Short", "happy", "0-10 mins", "Walk-on or quick line"),
    "open": (WAIT_OPEN, "Open", "happy", "11-35 mins", "Standard park queue"),
    "busy": (WAIT_BUSY, "Busy", "worried", "36-55 mins", "Busy line, plan ahead"),
    "peak": (WAIT_PEAK, "Peak", "worried", "56+ mins", "Long headline queue"),
    "closed": (WAIT_CLOSED, "Closed", "asleep", "Closed", "Ride paused or park shut"),
}

FONTS = {"heading": "Trebuchet MS", "body": "Segoe UI"}


def registerBundledFont():
    # Load Fredoka for this app only, before Tk checks which fonts are available.
    if sys.platform != "win32":
        return False
    fontPath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "Fredoka-Bold.ttf")
    if not os.path.isfile(fontPath):
        return False
    return ctypes.windll.gdi32.AddFontResourceExW(fontPath, 0x10, 0) > 0


def initFonts(root):
    # Look up names without worrying about how each system capitalises them.
    installed = {f.lower(): f for f in tkfont.families(root)}
    for name in ("Fredoka", "Trebuchet MS", "Segoe UI", "Helvetica", "Arial"):
        if name.lower() in installed:
            FONTS["heading"] = installed[name.lower()]
            break
    for name in ("Segoe UI", "Trebuchet MS", "Helvetica", "Arial"):
        if name.lower() in installed:
            FONTS["body"] = installed[name.lower()]
            break


# Keep titles bold and use a simpler typeface for longer lines of text.
def headingFont(size, weight="bold"):
    return (FONTS["heading"], size, weight)


def bodyFont(size, weight="normal"):
    return (FONTS["body"], size, weight)


def fitText(text, maxChars):
    # Use a short label where the full name is available elsewhere on the page.
    if len(text) <= maxChars:
        return text
    if maxChars <= 3:
        return text[:maxChars]
    return text[: maxChars - 2].rstrip() + ".."


def fitWidth(widget, text, font, width):
    # A wide letter like W takes more room than i, so count pixels here.
    tk = widget.tk
    if tk.call("font", "measure", font, text) <= width:
        return text
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if tk.call("font", "measure", font, text[:mid] + "...") <= width:
            low = mid
        else:
            high = mid - 1
    return text[:low].rstrip() + "..."
