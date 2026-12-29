import random
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser

from illustrations import drawMascot
from models import formatSavedStamp
from theme import (
    CARD_BG, CARD_HOVER, CTA_ACTIVE, CTA_ALT, CTA_PRIMARY, INK, INK_MUTED, PAGE_BG,
    SKY_BG, WAIT_SHORT, bodyFont, fitText, fitWidth, headingFont,
)
from ui import StickerButton, StickerCard, StickerChip, StickerList, drawRoundedRect, drawStickerBox, makeSearchBox

# Favourites uses the same filter row as the continents but checks saved IDs.
CONTINENTS = ["All", "North America", "Europe", "Asia", "Australia", "South America", "Favourites"]


class HomePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=PAGE_BG)
        self.app = app
        self.selectedContinent = "All"
        # Keep the search results separate so Reset can bring back the whole directory.
        self.filteredParks = []
        self.selectedPark = None
        self.hideEmpty = False
        self.checkStop = None
        self.cacheShown = False
        self.buildUi()

    def buildUi(self):
        hdr = tk.Frame(self, bg=PAGE_BG)
        hdr.pack(fill="x", pady=(0, 6))
        titleCol = tk.Frame(hdr, bg=PAGE_BG)
        titleCol.pack(side="left", fill="x", expand=True)
        tk.Label(titleCol, text="Explore theme parks", font=headingFont(18),
                 bg=PAGE_BG, fg=INK, anchor="w").pack(anchor="w")
        self.subLbl = tk.Label(titleCol, text="Loading live parks from Queue-Times.com...",
                               font=bodyFont(12), bg=PAGE_BG, fg=INK_MUTED, anchor="w")
        # Leave the title on the left and the directory actions on the right.
        self.subLbl.pack(anchor="w")
        StickerButton(hdr, "Random park", self.openRandomPark, fill=CTA_ALT, width=142, height=40).pack(side="right")

        self.checkBtn = StickerButton(hdr, "Check parks", self.checkParks, fill=SKY_BG,
                                      width=150, height=40)
        self.checkBtn.pack(side="right", padx=8)
        self.hideChip = StickerChip(hdr, "Hide empty", self.toggleEmpty, activeFill=CTA_ACTIVE,
                                    width=128, height=40)
        self.hideChip.pack(side="right")

        self.cacheCard = StickerCard(self, fill=CTA_ACTIVE, padX=12, padY=3, radius=11, shadow=3, height=40)
        self.cacheLbl = tk.Label(self.cacheCard.body, text="", font=bodyFont(11, "bold"), bg=CTA_ACTIVE, fg=INK, anchor="w")
        self.cacheLbl.pack(fill="x")

        # Typing updates the list quietly. Enter or Find park can report an empty result.
        self.searchRow = tk.Frame(self, bg=PAGE_BG)
        self.searchRow.pack(fill="x", pady=(0, 4))
        StickerButton(self.searchRow, "Reset", self.resetFilters, fill=CARD_BG, width=82, height=42).pack(side="right", padx=(8, 0))
        StickerButton(self.searchRow, "Find park", lambda: self.applyFilters(notifyEmpty=True),
                      fill=CTA_PRIMARY, width=106, height=42).pack(side="right", padx=(8, 0))
        self.searchCard, self.searchEntry, self.getQuery, self.clearQuery = makeSearchBox(
            self.searchRow, "Search park name, country or operator (e.g. Disney, Japan, Merlin)...",
            lambda _q: self.applyFilters(), lambda _q: self.applyFilters(notifyEmpty=True),
        )
        self.searchCard.pack(side="left", fill="x", expand=True)

        # Each button keeps its own continent name when the loop finishes.
        chipRow = tk.Frame(self, bg=PAGE_BG)
        chipRow.pack(fill="x", pady=(0, 4))
        self.contChips = {}
        for name in CONTINENTS:
            col = CTA_ALT if name == "Favourites" else CTA_ACTIVE
            chip = StickerChip(chipRow, name, lambda n=name: self.setContinent(n),
                               selected=(name == "All"), activeFill=col, height=36)
            chip.pack(side="left", padx=(0, 6))
            self.contChips[name] = chip
        self.countLbl = tk.Label(chipRow, text="", font=bodyFont(11, "bold"), bg=PAGE_BG, fg=INK_MUTED, anchor="e")
        self.countLbl.pack(side="right")

        # Keep shortcuts above the list so they stay visible while scrolling.
        self.favCard = StickerCard(self, fill=CARD_BG, padX=12, padY=6, radius=12, shadow=3, height=54)
        self.favCard.pack(fill="x", pady=(0, 4))
        tk.Label(self.favCard.body, text="Favourites:", font=headingFont(11),
                 bg=CARD_BG, fg=INK).pack(side="left", padx=(0, 8))
        self.favStrip = tk.Frame(self.favCard.body, bg=CARD_BG)
        self.favStrip.pack(side="left", fill="x", expand=True)

        # Reserve space for actions on the selected park before packing the list.
        botBar = StickerCard(self, fill=CARD_BG, padX=14, padY=6, radius=12, shadow=3, height=55)
        botBar.pack(side="bottom", fill="x", pady=(6, 0))
        self.selLbl = tk.Label(botBar.body, text="Select any theme park below to view live ride waits.",
                               font=bodyFont(11, "bold"), bg=CARD_BG, fg=INK, anchor="w")
        self.selLbl.configure(width=1)
        self.selLbl.pack(side="left", fill="x", expand=True)
        StickerButton(botBar.body, "Open rides", self.openSelectedPark, fill=CTA_PRIMARY,
                      width=122, height=36, parentBg=CARD_BG).pack(side="right")
        self.pinBtn = StickerButton(botBar.body, "Pin fav", self.toggleSelectedFav, fill=CTA_ACTIVE,
                                    width=92, height=36, parentBg=CARD_BG)
        self.pinBtn.pack(side="right", padx=(0, 8))
        StickerButton(botBar.body, "Open map", self.openSelectedMap, fill=SKY_BG,
                      width=110, height=36, parentBg=CARD_BG).pack(side="right", padx=(0, 8))

        self.parkList = StickerList(self, rowHeight=66, drawRow=self.drawParkRow,
                                    onSelect=self.onParkSelected, onDoubleClick=self.app.openParkRides,
                                    drawEmpty=self.drawEmptyState)
        self.parkList.pack(fill="both", expand=True)

    def refreshData(self, fromCache=False, savedAt=""):
        parks = self.app.parks
        # Sets count a country or operator once even if it has several parks.
        countries = len({p.country for p in parks})
        groups = len({p.groupName for p in parks})
        if parks:
            self.subLbl.configure(text=f"{len(parks)} theme parks across {countries} countries and {groups} operators")
        else:
            self.subLbl.configure(text="Directory unavailable. Press F5 to retry.")
        # Only show a save time when the directory actually came from disk or memory.
        if fromCache:
            # The badge shows the current mode. The banner describes this saved reply.
            self.cacheLbl.configure(text=f"Saved park list from {formatSavedStamp(savedAt)} (not live).")
            if not self.cacheShown:
                self.cacheCard.pack(fill="x", pady=(0, 6), before=self.searchRow)
                self.cacheShown = True
        elif self.cacheShown:
            self.cacheCard.pack_forget()
            self.cacheShown = False
        self.refreshFavouritesStrip()
        self.applyFilters()

    def refreshFavouritesStrip(self):
        # A pin may have been removed on Rides since this strip was last drawn.
        for child in self.favStrip.winfo_children():
            child.destroy()
        favParks = [self.app.parkMap[pid] for pid in self.app.favouriteIds if pid in self.app.parkMap]
        if not favParks:
            tk.Label(self.favStrip, text="Pin favourite parks to jump straight to their queues.",
                     font=bodyFont(12), bg=CARD_BG, fg=INK_MUTED).pack(side="left")
            return
        # Show four shortcuts here. The Favourites filter still includes every pin.
        for park in favParks[:4]:
            chip = StickerChip(self.favStrip, park.name,
                               lambda p=park: self.app.openParkRides(p),
                               selected=True, activeFill=SKY_BG, height=34, parentBg=CARD_BG)
            chip.pack(side="left", padx=(0, 6))

    def setContinent(self, name):
        self.selectedContinent = name
        for key, chip in self.contChips.items():
            chip.setVisual(selected=(key == name))
        self.applyFilters()

    def resetFilters(self):
        self.clearQuery()
        self.hideEmpty = False
        # Reset also brings back parks hidden by the No data filter.
        self.hideChip.setVisual(selected=False)
        self.setContinent("All")

    def applyFilters(self, notifyEmpty=False):
        q = self.getQuery()
        # A text search still applies when the user switches to Favourites.
        if self.selectedContinent == "Favourites":
            rows = [p for p in self.app.parks if self.app.isFavourite(p.parkId) and p.matchesFilter(query=q)]
        else:
            rows = [p for p in self.app.parks if p.matchesFilter(query=q, continent=self.selectedContinent)]
        # Keep unchecked parks visible until a valid reply confirms they have no rides.
        if self.hideEmpty:
            rows = [p for p in rows if p.parkId not in self.app.client.emptyParks]
        self.filteredParks = rows
        self.countLbl.configure(text=f"Showing {len(rows)} of {len(self.app.parks)} parks")
        self.parkList.setItems(rows)
        self.onParkSelected(rows[0] if rows else None)
        if notifyEmpty and not rows:
            messagebox.showwarning("No Parks Found", "No theme parks matched your search or continent filter.")

    def drawParkRow(self, canvas, x1, y1, x2, y2, park, selected, hovered):
        drawStickerBox(canvas, x1, y1, x2 - 4, y2, r=12, fill=CARD_HOVER if (selected or hovered) else CARD_BG, shadow=3)
        cy = (y1 + y2) // 2

        # Work from the right edge so the status and pin badges never cover the name.
        bx2 = x2 - 14
        bx1 = bx2 - 108
        empty = park.parkId in self.app.client.emptyParks
        drawRoundedRect(canvas, bx1, cy - 16, bx2, cy + 16, r=10, fill=CTA_ACTIVE if empty else WAIT_SHORT, outline=INK, width=2, tag="openRow")
        canvas.create_text((bx1 + bx2) // 2, cy, text="No data" if empty else "View rides", fill=INK, font=headingFont(11), tags="openRow")

        pinned = self.app.isFavourite(park.parkId)
        if pinned:
            px2 = bx1 - 10
            px1 = px2 - 82
            drawRoundedRect(canvas, px1, cy - 15, px2, cy + 15, r=9, fill=CTA_ACTIVE, outline=INK, width=2)
            canvas.create_text((px1 + px2) // 2, cy, text="Pinned", fill=INK, font=headingFont(10))
            rightLimit = px1 - 12
        else:
            rightLimit = bx1 - 12

        textW = max(160, rightLimit - (x1 + 20))
        canvas.create_text(x1 + 16, cy - 12, text=fitWidth(canvas, park.name, headingFont(13), textW),
                           anchor="w", fill=INK, font=headingFont(13))
        meta = f"{park.country}  |  {park.groupName}  |  {park.timezone}"
        canvas.create_text(x1 + 16, cy + 13, text=fitWidth(canvas, meta, bodyFont(12), textW),
                           anchor="w", fill=INK_MUTED, font=bodyFont(12))

    def drawEmptyState(self, canvas, w, h):
        cw, ch = min(480, w - 40), min(250, h - 24)
        x1, y1, cx = (w - cw) // 2, (h - ch) // 2, w // 2
        drawStickerBox(canvas, x1, y1, x1 + cw, y1 + ch, r=18, fill=CARD_BG, shadow=5)
        # An empty list can mean loading, a failed request or simply no matches.
        if self.app.loadingParks:
            mood, title, sub = "happy", "Loading theme parks...", "Fetching the live directory from Queue-Times.com"
        elif not self.app.parks:
            mood, title, sub = "worried", "Directory unavailable", "Check your connection and press F5."
        elif self.selectedContinent == "Favourites" and not self.app.favouriteIds:
            mood, title, sub = "happy", "No pinned parks yet", "Select any park and click Pin fav to save quick shortcuts."
        else:
            mood, title, sub = "worried", "No parks match your search", "Try a different keyword or click Reset."
        compact = ch < 222
        drawMascot(canvas, cx, y1 + (ch * 0.25 if compact else 84), min(88, ch * 0.35), mood=mood)
        canvas.create_text(cx, y1 + (ch * 0.55 if compact else 156), text=title, fill=INK, font=headingFont(15))
        canvas.create_text(cx, y1 + (ch * 0.78 if compact else 186), text=sub, fill=INK_MUTED, font=bodyFont(11), width=cw - 44, justify="center")

    def onParkSelected(self, park):
        self.selectedPark = park
        # Clear the previous park's details if a filter removes the last result.
        if not park:
            self.selLbl.configure(text="Select a park from the list to open its live rides.")
            self.pinBtn.setVisual(text="Pin fav", fill=CTA_ACTIVE)
            return
        self.selLbl.configure(text=f"{fitText(park.name, 34)}  |  {park.country}  |  {park.timezone}")
        pinned = self.app.isFavourite(park.parkId)
        self.pinBtn.setVisual(text="Unpin" if pinned else "Pin fav", fill=CTA_ALT if pinned else CTA_ACTIVE)

    def openSelectedPark(self):
        if not self.selectedPark:
            messagebox.showinfo("Select a Park", "Click a theme park in the list first.")
            return
        self.app.openParkRides(self.selectedPark)

    def openRandomPark(self):
        # Choose from the current results and skip parks known to have no rides.
        pool = [p for p in self.filteredParks if p.parkId not in self.app.client.emptyParks]
        if not pool:
            messagebox.showinfo("No random match", "Try other filters or open a park directly to retry.")
            return
        self.app.openParkRides(random.choice(pool))

    def toggleSelectedFav(self):
        if not self.selectedPark:
            messagebox.showinfo("Select a Park", "Click a theme park first to pin or unpin it.")
            return
        self.app.toggleFavouritePark(self.selectedPark)
        # Unpinning a favourite should remove it from this filtered view straight away.
        if self.selectedContinent == "Favourites":
            self.applyFilters()
        else:
            self.onParkSelected(self.selectedPark)
            self.parkList.redraw()

    def openSelectedMap(self):
        if not self.selectedPark:
            messagebox.showinfo("Select a Park", "Click a theme park first to view its map location.")
            return
        webbrowser.open(self.selectedPark.mapUrl())

    def toggleEmpty(self):
        self.hideEmpty = not self.hideEmpty
        self.hideChip.setVisual(selected=self.hideEmpty)
        self.applyFilters()

    def checkParks(self):
        # The same button starts the check and lets the user stop it early.
        if self.checkStop:
            self.checkStop.set()
            self.checkBtn.setVisual(text="Stopping...")
            return
        parks = list(self.app.parks)
        if not parks or self.app.client.offlineDemo:
            messagebox.showinfo("Check parks", "Load the directory online with Offline demo off first.")
            return
        if not messagebox.askyesno("Check parks", f"Check {len(parks)} parks one at a time? "
                                   "This can take several minutes. Press Stop to finish early."):
            return
        self.checkStop = threading.Event()
        self.checkBtn.setVisual(text="Stop check")
        threading.Thread(target=self.scanParks, args=(parks, self.checkStop), daemon=True).start()

    def scanParks(self, parks, stop):
        empty = []
        checked = failures = 0
        for done, park in enumerate(parks, 1):
            # Check one park at a time and stop if the user switches to the offline demo.
            if stop.is_set() or self.app.client.offlineDemo:
                break
            try:
                if self.app.client.checkPark(park.parkId) == 0:
                    empty.append(park.name)
                checked += 1
                failures = 0
            except ConnectionError:
                failures += 1
                # Three failures in a row could mean the connection has dropped.
                if failures >= 3:
                    break
            self.app.postUi(lambda n=done: self.checkBtn.setVisual(text=f"Stop {n}/{len(parks)}"))
            # Waiting on the stop signal lets the button interrupt the pause between requests.
            if done < len(parks) and stop.wait(1):
                break
        self.app.postUi(lambda: self.finishCheck(checked, len(parks), empty))

    def finishCheck(self, checked, total, empty):
        self.checkStop = None
        self.checkBtn.setVisual(text="Check parks")
        self.applyFilters()
        # Keep failed and skipped requests separate from confirmed empty replies.
        summary = (f"With rides: {checked - len(empty)}    Empty: {len(empty)}    "
                   f"Unverified: {total - checked}")
        if empty:
            summary += "\n\nNo rides listed on this check:\n" + "\n".join(empty[:18])
            if len(empty) > 18:
                summary += f"\nAnd {len(empty) - 18} more. Look for No data on Home."
        messagebox.showinfo("Park data check", summary)