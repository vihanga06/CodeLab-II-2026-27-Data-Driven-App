import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser

from illustrations import drawMascot
from models import ATTRIBUTION_URL
from theme import (
    CARD_BG, CTA_ACTIVE, CTA_PRIMARY, INK, INK_MUTED, PAGE_BG, SKY_BG,
    WAIT_TIERS, bodyFont, headingFont,
)
from ui import StickerButton, StickerCard, drawRoundedRect

# Keep the key names and their actions together so they line up in the guide.
SHORTCUTS = (
    ("1 - 4", "Switch pages outside search fields."),
    ("F5 / Ctrl+R", "Refresh this page or test the API."),
    ("Esc", "Clear search and filters."),
    ("Up / Down", "Select a park, ride or stop."),
    ("Enter / Space", "Activate the selected item."),
    ("Left / Right", "Change Land or Sort. Tab moves focus."),
)


class HelpPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=PAGE_BG)
        self.app = app
        self.pinging = False
        self.buildUi()

    def buildUi(self):
        hdr = tk.Frame(self, bg=PAGE_BG)
        hdr.pack(fill="x", pady=(0, 6))
        tk.Label(hdr, text="Help and Queue Pals guide", font=headingFont(18),
                 bg=PAGE_BG, fg=INK, anchor="w").pack(anchor="w")
        tk.Label(hdr, text="How each page works, wait colours, shortcuts and live API checks",
                 font=bodyFont(12), bg=PAGE_BG, fg=INK_MUTED, anchor="w").pack(anchor="w")

        # Pack the test controls first so the four help cards cannot push them off screen.
        diag = StickerCard(self, fill=CARD_BG, padX=14, padY=6, radius=12, shadow=3, height=55)
        diag.pack(side="bottom", fill="x", pady=(8, 0))
        self.apiLbl = tk.Label(diag.body, text="API status: Use Test API to check the connection.",
                               font=bodyFont(11, "bold"), bg=CARD_BG, fg=INK, anchor="w")
        self.apiLbl.configure(width=1)
        self.apiLbl.pack(side="left", fill="x", expand=True)
        StickerButton(diag.body, "Queue-Times.com", lambda: webbrowser.open(ATTRIBUTION_URL),
                      fill=SKY_BG, width=164, height=36, parentBg=CARD_BG).pack(side="right")
        self.demoBtn = StickerButton(diag.body, "Offline demo: Off", self.toggleOfflineDemo,
                                     fill=CARD_BG, width=162, height=36, parentBg=CARD_BG)
        self.demoBtn.pack(side="right", padx=(0, 8))
        self.testBtn = StickerButton(diag.body, "Test API", self.testApiConnection,
                                     fill=CTA_PRIMARY, width=104, height=36, parentBg=CARD_BG)
        self.testBtn.pack(side="right", padx=(0, 8))

        grid = tk.Frame(self, bg=PAGE_BG)
        # Give the cards equal space even when one explanation wraps onto another line.
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="hg")
        grid.columnconfigure(1, weight=1, uniform="hg")
        grid.rowconfigure(0, weight=1, uniform="hr")
        grid.rowconfigure(1, weight=1, uniform="hr")

        # Group the main actions by page so a new user can find the next step.
        c1 = StickerCard(grid, fill=CARD_BG, padX=12, padY=5, radius=14, shadow=4)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 6))
        tk.Label(c1.body, text="How to use Queue Pals", font=headingFont(13), bg=CARD_BG, fg=INK, anchor="w").pack(anchor="w", pady=(0, 6))
        self.guide = self.helpText(c1.body, (
            "Home: Search for a park or pin a favourite.",
            "Use Check parks, then Hide empty to filter the list.",
            "Rides: Filter waits and press Enter to add a ride.",
            "Day Pass: Use F5 to refresh, then sort or export.",
        ))

        # Redraw the key when the available height changes.
        c2 = StickerCard(grid, fill=CARD_BG, padX=12, padY=5, radius=14, shadow=4)
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 6))
        tk.Label(c2.body, text="Wait colour and mascot key", font=headingFont(13), bg=CARD_BG, fg=INK, anchor="w").pack(anchor="w", pady=(0, 4))
        self.keyCanvas = tk.Canvas(c2.body, bg=CARD_BG, highlightthickness=0, bd=0)
        self.keyCanvas.pack(fill="both", expand=True)
        self.keyCanvas.bind("<Configure>", lambda _e: self.drawColourKey())

        # Explain the difference between a saved reply, a closed park and an empty list.
        c3 = StickerCard(grid, fill=CARD_BG, padX=12, padY=5, radius=14, shadow=4)
        c3.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(6, 0))
        tk.Label(c3.body, text="Live data, closed parks and cache", font=headingFont(13), bg=CARD_BG, fg=INK, anchor="w").pack(anchor="w", pady=(0, 6))
        self.policy = self.helpText(c3.body, (
            "A yellow banner marks saved data. Check its date.",
            "No data means no rides were listed. Try F5 later.",
            "If all rides are closed, use Peek to see them.",
            "Offline demo uses saved data. Turn it off to go live.",
        ))

        # Keep the key names on the left so they are easy to scan.
        c4 = StickerCard(grid, fill=CARD_BG, padX=12, padY=5, radius=14, shadow=4)
        c4.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(6, 0))
        tk.Label(c4.body, text="Keyboard and mouse controls", font=headingFont(13), bg=CARD_BG, fg=INK, anchor="w").pack(anchor="w", pady=(0, 4))
        self.keyMapCanvas = tk.Canvas(c4.body, bg=CARD_BG, highlightthickness=0, bd=0)
        self.keyMapCanvas.pack(fill="both", expand=True)
        self.keyMapCanvas.bind("<Configure>", lambda _e: self.drawShortcuts())

    @staticmethod
    def helpText(parent, lines):
        label = tk.Label(parent, text="\n".join(lines), font=bodyFont(12), bg=CARD_BG,
                         fg=INK, justify="left", anchor="nw", wraplength=410)
        label.pack(fill="both", expand=True)

        def resize(event):
            # Only add blank lines when the card has enough height for all four tips.
            gap = "\n\n" if event.height >= 192 else "\n"
            label.configure(wraplength=max(200, event.width - 8), text=gap.join(lines))

        label.bind("<Configure>", resize)
        return label

    def drawColourKey(self):
        c = self.keyCanvas
        c.delete("all")
        w, h = max(c.winfo_width(), 380), max(c.winfo_height(), 60)
        # Read the same colours and wait ranges that the ride cards use.
        tiers = list(WAIT_TIERS.values())
        rowH = min(38, (h - 8) / len(tiers))
        half = min(14, rowH / 2 - 2)
        for idx, (col, word, mood, rng, tip) in enumerate(tiers):
            cy = 4 + (idx + 0.5) * rowH
            drawRoundedRect(c, 2, cy - half, 182, cy + half, r=10, fill=col, outline=INK, width=2)
            drawMascot(c, 22, cy, min(25, int(half * 1.28)), mood=mood, hatFill=CARD_BG)
            c.create_text(42, cy, text=f"{word} ({rng})" if word != "Closed" else "Closed",
                          anchor="w", fill=INK, font=headingFont(10))
            c.create_text(192, cy, text=tip, anchor="w", fill=INK_MUTED, font=bodyFont(11), width=max(120, w - 196))

    def drawShortcuts(self):
        c = self.keyMapCanvas
        c.delete("all")
        # Share the available height across all six shortcuts.
        w, h = max(c.winfo_width(), 380), max(c.winfo_height(), 60)
        rowH = min(33, (h - 8) / len(SHORTCUTS))
        half = min(13, rowH / 2 - 2)
        for idx, (keyTxt, desc) in enumerate(SHORTCUTS):
            cy = 4 + (idx + 0.5) * rowH
            drawRoundedRect(c, 2, cy - half, 116, cy + half, r=8, fill=CTA_ACTIVE, outline=INK, width=2)
            c.create_text(59, cy, text=keyTxt, fill=INK, font=headingFont(10))
            c.create_text(126, cy, text=desc, anchor="w", fill=INK, font=bodyFont(11), width=max(140, w - 130))

    def testApiConnection(self):
        # Ignore extra clicks until the current connection check finishes.
        if self.pinging:
            return
        self.pinging = True
        self.testBtn.setEnabled(False)
        self.testBtn.setVisual(text="Testing...")
        self.apiLbl.configure(text="Pinging https://queue-times.com/parks.json ...")

        def worker():
            try:
                ms, groups, parks = self.app.client.pingApi()
                self.app.postUi(lambda: self.finishPing(True, f"{ms} ms ({parks} parks, {groups} operators)"))
            except ConnectionError as err:
                # Copy the error message now because Tk runs this callback later.
                self.app.postUi(lambda detail=str(err): self.finishPing(False, detail))

        threading.Thread(target=worker, daemon=True).start()

    def finishPing(self, ok, detail):
        # Enable another test even when the last connection failed.
        self.pinging = False
        self.testBtn.setEnabled(True)
        self.testBtn.setVisual(text="Test API")
        if ok:
            self.apiLbl.configure(text=f"API healthy: {detail}")
            messagebox.showinfo("API Connection Healthy", f"Connected to Queue-Times.com in {detail}.")
        else:
            self.apiLbl.configure(text=f"API error: {detail}")
            messagebox.showerror("API Connection Error", f"Could not reach Queue-Times.com:\n{detail}")

    def toggleOfflineDemo(self):
        # All pages share this client, so the demo affects every new request.
        self.app.client.offlineDemo = not self.app.client.offlineDemo
        on = self.app.client.offlineDemo
        self.demoBtn.setVisual(text="Offline demo: On" if on else "Offline demo: Off",
                               fill=CTA_ACTIVE if on else CARD_BG)
        self.app.onOfflineDemoChanged()
        if on:
            messagebox.showinfo("Offline Demo Enabled",
                                "Live API calls are now blocked so you can verify cached fallback states.")
        else:
            messagebox.showinfo("Offline Demo Disabled", "Live Queue-Times.com API requests are active again.")