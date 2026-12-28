import tkinter as tk

from theme import (
    CARD_BG, CARD_HOVER, CTA_ACTIVE, CTA_ALT, FOCUS_RING, INK, INK_MUTED, PAGE_BG,
    bodyFont, fitWidth, headingFont,
)


def drawRoundedRect(canvas, x1, y1, x2, y2, r=12, fill="", outline="", width=2, tag=None):
    # Limit the corner radius so the curves meet cleanly on small buttons.
    r = max(2, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    kw = {"smooth": True, "splinesteps": 18, "fill": fill, "outline": outline, "width": width}
    if tag:
        kw["tags"] = tag
    return canvas.create_polygon(pts, **kw)


def drawStickerBox(canvas, x1, y1, x2, y2, r=12, fill=CARD_BG, outline=INK, width=2, shadow=4, focused=False, tag=None):
    # Draw the focus ring and shadow first so the label stays on top.
    if focused:
        drawRoundedRect(canvas, x1 - 2, y1 - 2, x2 + shadow + 2, y2 + shadow + 2,
                        r=r + 3, fill="", outline=FOCUS_RING, width=3, tag=tag)
    if shadow > 0:
        drawRoundedRect(canvas, x1 + shadow, y1 + shadow, x2 + shadow, y2 + shadow,
                        r=r, fill=INK, outline="", width=0, tag=tag)
    return drawRoundedRect(canvas, x1, y1, x2, y2, r=r, fill=fill, outline=outline, width=width, tag=tag)


# The canvas draws the border. A frame inside it holds normal Tk widgets.
class StickerCard(tk.Canvas):
    def __init__(self, parent, fill=CARD_BG, padX=12, padY=8, radius=14, shadow=4, parentBg=PAGE_BG, height=160):
        super().__init__(parent, bg=parentBg, height=height, highlightthickness=0, bd=0)
        self.fill, self.padX, self.padY = fill, padX, padY
        self.radius, self.shadow, self.focused = radius, shadow, False
        self.body = tk.Frame(self, bg=fill)
        self.winId = self.create_window(padX, padY, window=self.body, anchor="nw")
        self.bind("<Configure>", lambda _e: self.redraw())

    def setFocused(self, focused):
        self.focused = focused
        self.redraw()

    def redraw(self):
        # Only replace the background when resizing. Keep the widgets inside the card.
        self.delete("bg")
        w, h, sh = max(self.winfo_width(), 60), max(self.winfo_height(), 34), self.shadow
        self.itemconfigure(self.winId, width=max(20, w - self.padX * 2 - sh - 4),
                           height=max(14, h - self.padY * 2 - sh - 4))
        self.coords(self.winId, self.padX + 2, self.padY + 2)
        drawStickerBox(self, 3, 3, w - 3 - sh, h - 3 - sh, r=self.radius,
                       fill=self.fill, shadow=sh, focused=self.focused, tag="bg")
        self.tag_lower("bg")


# Give mouse clicks, Enter and Space the same button action.
class StickerButton(tk.Canvas):
    def __init__(self, parent, text, command, fill=CARD_BG, width=120, height=40, fontSize=11, parentBg=PAGE_BG):
        super().__init__(parent, width=width, height=height, bg=parentBg,
                         highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.text, self.command, self.fill = text, command, fill
        self.btnW, self.btnH, self.fontSize = width, height, fontSize
        self.hovered = self.pressed = self.focused = False
        self.enabled = True
        self.bind("<Enter>", lambda _e: self.setVisual(hovered=True))
        self.bind("<Leave>", lambda _e: self.setVisual(hovered=False, pressed=False))
        self.bind("<ButtonPress-1>", self.onPress)
        self.bind("<ButtonRelease-1>", self.onRelease)
        self.bind("<FocusIn>", lambda _e: self.setVisual(focused=True))
        self.bind("<FocusOut>", lambda _e: self.setVisual(focused=False))
        self.bind("<Return>", lambda _e: self.trigger())
        self.bind("<space>", lambda _e: self.trigger())
        self.redraw()

    def setVisual(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.redraw()

    def setEnabled(self, enabled):
        self.enabled = enabled
        # Tab should skip a button while its request is already running.
        self.configure(cursor="hand2" if enabled else "arrow", takefocus=int(enabled))
        self.redraw()

    def onPress(self, _e):
        if self.enabled:
            self.focus_set()
            self.setVisual(pressed=True)

    def onRelease(self, e):
        # Dragging off a pressed button lets the user cancel the click.
        wasPressed = self.pressed
        self.setVisual(pressed=False)
        if wasPressed and 0 <= e.x <= self.btnW and 0 <= e.y <= self.btnH:
            self.trigger()

    def trigger(self):
        if self.enabled and self.command:
            self.command()

    def redraw(self):
        self.delete("all")
        w, h, sh = self.btnW, self.btnH, 3
        # Move the label with the button face so it looks pressed.
        dx = 2 if self.pressed else 0
        fillCol = "#E5DFD2" if not self.enabled else (CARD_HOVER if self.hovered and self.fill == CARD_BG else self.fill)
        drawStickerBox(self, 3 + dx, 3 + dx, w - 3 - sh + dx, h - 3 - sh + dx,
                       r=11, fill=fillCol, shadow=sh - dx, focused=self.focused)
        label = fitWidth(self, self.text, headingFont(self.fontSize), w - 18)
        self.create_text((w - sh) // 2 + dx, (h - sh) // 2 + dx, text=label,
                         fill=INK if self.enabled else INK_MUTED, font=headingFont(self.fontSize))


# Use one control for filters and status badges. Only filters take focus.
class StickerChip(tk.Canvas):
    def __init__(self, parent, text, onClick, selected=False, activeFill=CTA_ACTIVE,
                 idleFill=CARD_BG, width=None, height=36, parentBg=PAGE_BG):
        # Measure the label so short names leave room for longer ones beside them.
        if width is None:
            labelWidth = parent.tk.call("font", "measure", headingFont(11), text)
            width = min(190, max(64, labelWidth + 28))
        super().__init__(parent, width=width, height=height, bg=parentBg,
                         highlightthickness=0, bd=0, cursor="hand2" if onClick else "arrow",
                         takefocus=1 if onClick else 0)
        self.text, self.onClick, self.selected = text, onClick, selected
        self.activeFill, self.idleFill = activeFill, idleFill
        self.chipW, self.chipH = width, height
        self.hovered = self.focused = False
        if onClick:
            self.bind("<Enter>", lambda _e: self.setVisual(hovered=True))
            self.bind("<Leave>", lambda _e: self.setVisual(hovered=False))
            self.bind("<Button-1>", self.onActivate)
            self.bind("<FocusIn>", lambda _e: self.setVisual(focused=True))
            self.bind("<FocusOut>", lambda _e: self.setVisual(focused=False))
            self.bind("<Return>", self.onActivate)
            self.bind("<space>", self.onActivate)
        self.redraw()

    def setVisual(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.redraw()

    def onActivate(self, _e=None):
        self.focus_set()
        if self.onClick:
            self.onClick()

    def redraw(self):
        self.delete("all")
        # A flat badge shows information. A raised one can be pressed.
        w, h = self.chipW, self.chipH
        sh = 0 if self.onClick is None else (3 if self.selected else 2)
        fill = self.activeFill if self.selected else (CARD_HOVER if self.hovered else self.idleFill)
        drawStickerBox(self, 3, 3, w - 3 - sh, h - 3 - sh, r=11, fill=fill, shadow=sh, focused=self.focused)
        font = headingFont(11)
        label = fitWidth(self, self.text, font, w - 18)
        self.create_text((w - sh) // 2, (h - sh) // 2, text=label, fill=INK, font=font)


# The land and sort controls each show one choice at a time.
class CycleChip(StickerChip):
    def __init__(self, parent, prefix, options, onChange, width=186, height=36, fill=CTA_ALT, parentBg=PAGE_BG):
        self.prefix, self.options, self.index, self.onChange = prefix, list(options) or ["All"], 0, onChange
        super().__init__(parent, "", lambda: self.step(1), selected=True,
                         activeFill=fill, idleFill=fill, width=width, height=height, parentBg=parentBg)
        self.setVisual(text=self.displayLabel())
        self.bind("<Left>", lambda _e: self.step(-1))
        self.bind("<Right>", lambda _e: self.step(1))
        self.bind("<Button-3>", lambda _e: self.step(-1))

    def displayLabel(self):
        fixed = self.tk.call("font", "measure", headingFont(11), f"{self.prefix}:  >")
        return f"{self.prefix}: {fitWidth(self, self.get(), headingFont(11), self.chipW - fixed - 20)} >"

    def get(self):
        return self.options[self.index] if self.options else ""

    def setOptions(self, options, selected=None):
        self.options = list(options) or ["All"]
        # Keep the current land after a refresh if the API still lists it.
        self.index = self.options.index(selected) if selected in self.options else 0
        self.setVisual(text=self.displayLabel())

    def setSelectedValue(self, value):
        if value in self.options:
            self.index = self.options.index(value)
            self.setVisual(text=self.displayLabel())

    def step(self, delta):
        # Wrap around at both ends so the arrow keys can keep cycling.
        self.index = (self.index + delta) % len(self.options)
        self.setVisual(text=self.displayLabel())
        if self.onChange:
            self.onChange(self.get())


# Home, Rides and Day Pass share the scrolling code but draw different rows.
class StickerList(tk.Canvas):
    def __init__(self, parent, rowHeight, drawRow, onClick=None, onDoubleClick=None,
                 onSelect=None, drawEmpty=None, parentBg=PAGE_BG):
        super().__init__(parent, bg=parentBg, highlightthickness=0, bd=0, takefocus=1)
        self.rowHeight, self.drawRow = rowHeight, drawRow
        self.onClick, self.onDoubleClick, self.onSelect, self.drawEmpty = onClick, onDoubleClick, onSelect, drawEmpty
        self.items, self.topIdx, self.selectedIdx, self.hoverIdx = [], 0, -1, -1
        self.focused = self.draggingThumb = False
        self.thumbBounds = (0, 0, 0, 0)

        self.bind("<Configure>", lambda _e: self.redraw())
        self.bind("<Motion>", lambda e: self.setHover(-1 if e.x >= self.winfo_width() - 24 else self.rowAt(e.y)))
        self.bind("<Leave>", lambda _e: self.setHover(-1))
        self.bind("<Button-1>", self.onPress)
        self.bind("<B1-Motion>", self.onDrag)
        self.bind("<ButtonRelease-1>", lambda _e: setattr(self, "draggingThumb", False))
        self.bind("<Double-Button-1>", self.onDblClick)
        self.bind("<MouseWheel>", self.onWheel)
        self.bind("<FocusIn>", lambda _e: self.setFocused(True))
        self.bind("<FocusOut>", lambda _e: self.setFocused(False))
        self.bind("<Up>", lambda _e: self.moveSelection(-1))
        self.bind("<Down>", lambda _e: self.moveSelection(1))
        self.bind("<Return>", self.onReturn)
        self.bind("<space>", self.onReturn)

    def setFocused(self, focused):
        self.focused = focused
        self.redraw()

    def setHover(self, idx):
        if idx != self.hoverIdx:
            self.hoverIdx = idx
            self.configure(cursor="hand2" if idx >= 0 else "arrow")
            self.redraw()

    def setItems(self, items, resetScroll=True, keepSelection=False):
        self.items = list(items)
        if resetScroll:
            self.topIdx = 0
        # A new search starts at the top. Reordering a ticket can keep the same row selected.
        self.selectedIdx = -1 if not self.items else (self.selectedIdx if keepSelection and 0 <= self.selectedIdx < len(self.items) else 0)
        self.clampTop()
        self.redraw()

    def visibleCount(self):
        # Count complete rows only, allowing for the gap above the first card.
        return max(1, (self.winfo_height() - 6) // self.rowHeight)

    def clampTop(self):
        # A shorter list after filtering may no longer reach the old scroll position.
        self.topIdx = max(0, min(self.topIdx, max(0, len(self.items) - self.visibleCount())))

    def rowAt(self, y):
        # Convert the click's height into a row, then account for the rows above the screen.
        # Ignore the gap between cards so a near miss cannot add a ride.
        row, offset = divmod(y - 6, self.rowHeight)
        idx = self.topIdx + row
        if row < 0 or row >= self.visibleCount() or offset > self.rowHeight - 9:
            return -1
        return idx if 0 <= idx < len(self.items) else -1

    def onPress(self, e):
        # Remember what was clicked before a focus change redraws the canvas.
        openRow = "openRow" in self.gettags("current")
        self.focus_set()
        tx1, ty1, tx2, ty2 = self.thumbBounds
        # Grab the scroll handle without opening the card behind it.
        if tx2 and tx1 - 4 <= e.x <= tx2 + 4 and ty1 <= e.y <= ty2:
            self.draggingThumb = True
            return
        idx = self.rowAt(e.y) if e.x < self.winfo_width() - 24 else -1
        if idx >= 0:
            self.selectedIdx = idx
            self.redraw()
            if self.onSelect:
                self.onSelect(self.items[idx])
            if openRow and self.onDoubleClick:
                self.onDoubleClick(self.items[idx])
            elif self.onClick:
                self.onClick(self.items[idx])

    def onDrag(self, e):
        maxTop = max(0, len(self.items) - self.visibleCount())
        if not self.draggingThumb or maxTop <= 0:
            return
        # Turn the pointer position into a fraction of the available scroll distance.
        ratio = max(0.0, min(1.0, (e.y - 10) / max(1, self.winfo_height() - 20)))
        newTop = int(round(ratio * maxTop))
        if newTop != self.topIdx:
            self.topIdx = newTop
            self.redraw()

    def onDblClick(self, e):
        idx = self.rowAt(e.y) if e.x < self.winfo_width() - 24 else -1
        if idx >= 0 and self.onDoubleClick:
            self.onDoubleClick(self.items[idx])

    def onWheel(self, e):
        prev = self.topIdx
        self.topIdx += -2 if e.delta > 0 else 2
        self.clampTop()
        if self.topIdx != prev:
            self.redraw()

    def moveSelection(self, delta):
        if not self.items:
            return "break"
        # When the selection crosses the edge, scroll just enough to keep it visible.
        self.selectedIdx = 0 if self.selectedIdx < 0 else max(0, min(len(self.items) - 1, self.selectedIdx + delta))
        vis = self.visibleCount()
        self.topIdx = self.selectedIdx if self.selectedIdx < self.topIdx else (self.selectedIdx - vis + 1 if self.selectedIdx >= self.topIdx + vis else self.topIdx)
        self.redraw()
        if self.onSelect:
            self.onSelect(self.items[self.selectedIdx])
        return "break"

    def onReturn(self, _e):
        if 0 <= self.selectedIdx < len(self.items):
            # Enter opens a park on Home and adds a ride on Rides.
            fn = self.onDoubleClick or self.onClick
            if fn:
                fn(self.items[self.selectedIdx])
        return "break"

    def redraw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), 320), max(self.winfo_height(), 110)
        if self.focused:
            drawRoundedRect(self, 1, 1, w - 1, h - 1, r=14, fill="", outline=FOCUS_RING, width=3)
        if not self.items:
            self.thumbBounds = (0, 0, 0, 0)
            if self.drawEmpty:
                self.drawEmpty(self, w, h)
            return

        self.clampTop()
        vis = self.visibleCount()
        hasScroll = len(self.items) > vis
        rowRight = w - (26 if hasScroll else 8)
        # Only draw the rows that fit. Scrolling changes which item appears first.
        for slot in range(vis):
            idx = self.topIdx + slot
            if idx >= len(self.items):
                break
            y1 = 6 + slot * self.rowHeight
            self.drawRow(self, 6, y1, rowRight, y1 + self.rowHeight - 9, self.items[idx],
                         idx == self.selectedIdx, idx == self.hoverIdx)

        if hasScroll:
            tx1, tx2, ty1, ty2 = w - 16, w - 6, 8, h - 8
            drawRoundedRect(self, tx1, ty1, tx2, ty2, r=5, fill=CARD_HOVER, outline=INK, width=2)
            # A longer list gets a shorter handle, but leave enough to grab with the mouse.
            trackH = max(20, ty2 - ty1 - 4)
            thumbH = max(28, int(trackH * (vis / len(self.items))))
            thumbY = ty1 + 2 + int((trackH - thumbH) * (self.topIdx / max(1, len(self.items) - vis)))
            self.thumbBounds = (tx1, thumbY, tx2, thumbY + thumbH)
            drawRoundedRect(self, tx1 + 1, thumbY, tx2 - 1, thumbY + thumbH,
                            r=4, fill=CTA_ACTIVE, outline=INK, width=2)
        else:
            self.thumbBounds = (0, 0, 0, 0)


def makeSearchBox(parent, placeholder, onChange, onSubmit, parentBg=PAGE_BG):
    card = StickerCard(parent, fill=CARD_BG, padX=12, padY=6, radius=12, shadow=3, parentBg=parentBg, height=42)
    var = tk.StringVar(value=placeholder)
    # Track the example text separately so it never becomes part of a search.
    state = {"ph": True}
    entry = tk.Entry(card.body, textvariable=var, bd=0, highlightthickness=0,
                     bg=CARD_BG, fg=INK_MUTED, insertbackground=INK, font=bodyFont(12))
    entry.pack(fill="both", expand=True)

    def getText():
        return "" if state["ph"] else var.get().strip()

    def clear():
        state["ph"] = entry.focus_get() != entry
        var.set(placeholder if state["ph"] else "")
        entry.configure(fg=INK_MUTED if state["ph"] else INK)

    def onFocusIn(_e):
        card.setFocused(True)
        if state["ph"]:
            state["ph"] = False
            var.set("")
            entry.configure(fg=INK)

    def onFocusOut(_e):
        # Bring the example back if the user leaves the box blank.
        card.setFocused(False)
        if not var.get().strip():
            clear()

    entry.bind("<FocusIn>", onFocusIn)
    entry.bind("<FocusOut>", onFocusOut)
    # Watch the text itself so pasting with the mouse also updates the results.
    var.trace_add("write", lambda *_: onChange(getText()) if not state["ph"] else None)
    entry.bind("<Return>", lambda _e: onSubmit(getText()))
    return card, entry, getText, clear