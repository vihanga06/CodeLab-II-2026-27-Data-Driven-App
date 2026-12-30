import datetime
import threading
import tkinter as tk
from tkinter import messagebox

from illustrations import drawMascot
from models import formatSavedStamp
from theme import (
    CARD_BG, CARD_HOVER, CTA_ACTIVE, CTA_ALT, CTA_PRIMARY, INK, INK_MUTED, PAGE_BG,
    SKY_BG, WAIT_CLOSED, WAIT_PEAK, WAIT_SHORT, WAIT_TIERS, bodyFont, fitText, fitWidth, headingFont,
)
from ui import CycleChip, StickerButton, StickerCard, StickerChip, StickerList, drawRoundedRect, drawStickerBox, makeSearchBox

SORT_OPTIONS = ["Wait high-low", "Wait low-high", "Ride A-Z", "Land A-Z"]


class RidesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=PAGE_BG)
        self.app = app
        self.park = None
        # Keep all rides here so changing a filter needs no new API request.
        self.rides = []
        self.filteredRides = []
        self.statusMode = "all"
        self.showClosedList = False
        self.loading = False
        self.lastError = ""
        self.lastFromCache = False
        self.lastSavedAt = ""
        self.cacheShown = False
        self.peekBtnWin = None
        self.buildUi()
        self.updateBoard()
        self.tickClock()

    def buildUi(self):
        topRow = tk.Frame(self, bg=PAGE_BG)
        topRow.pack(fill="x", pady=(0, 8))

        titleCol = tk.Frame(topRow, bg=PAGE_BG)
        titleCol.pack(side="left", fill="x", expand=True)
        self.parkTitle = tk.Label(titleCol, text="Pick a park from Home", font=headingFont(18),
                                  bg=PAGE_BG, fg=INK, anchor="w")
        # Let the title take the space left after the three buttons have been packed.
        self.parkTitle.configure(width=1)
        self.parkTitle.pack(fill="x")
        self.parkMeta = tk.Label(titleCol, text="Live wait times update from Queue-Times.com",
                                 font=bodyFont(12), bg=PAGE_BG, fg=INK_MUTED, anchor="w")
        self.parkMeta.configure(width=1)
        self.parkMeta.pack(fill="x")

        self.favBtn = StickerButton(topRow, "Pin fav", self.toggleFav, fill=CARD_BG, width=96, height=40)
        self.favBtn.pack(side="right", padx=(8, 0))
        self.refreshBtn = StickerButton(topRow, "Refresh (F5)", self.refreshLive, fill=CTA_PRIMARY, width=134, height=40)
        self.refreshBtn.pack(side="right", padx=(8, 0))
        self.switchBtn = StickerButton(topRow, "All parks", lambda: self.app.showPage("home"), fill=SKY_BG, width=102, height=40)
        self.switchBtn.pack(side="right")

        self.cacheCard = StickerCard(self, fill=CTA_ACTIVE, padX=12, padY=3, radius=11, shadow=3, height=40)
        self.cacheLbl = tk.Label(self.cacheCard.body, text="", font=bodyFont(11, "bold"), bg=CTA_ACTIVE, fg=INK, anchor="w")
        self.cacheLbl.pack(fill="x")

        self.summaryCard = StickerCard(self, fill=CARD_BG, padX=12, padY=5, radius=12, shadow=3, height=50)
        self.summaryCard.pack(fill="x", pady=(0, 6))
        self.sumTags = []
        # The summary covers the whole park, even when a filter hides some rides.
        for text, bg, w in (("Open: --", WAIT_SHORT, 134), ("Avg: --", CTA_ACTIVE, 110), ("Peak: --", WAIT_PEAK, 290)):
            tag = StickerChip(self.summaryCard.body, text, None, selected=True, activeFill=bg,
                              width=w, height=33, parentBg=CARD_BG)
            tag.pack(side="left", padx=(0, 8))
            self.sumTags.append(tag)
        self.sumSync = tk.Label(self.summaryCard.body, text="No park loaded", font=bodyFont(11, "bold"),
                                bg=CARD_BG, fg=INK_MUTED, anchor="e")
        self.sumSync.pack(side="right")

        ctrlA = tk.Frame(self, bg=PAGE_BG)
        ctrlA.pack(fill="x", pady=(0, 5))
        self.sortChip = CycleChip(ctrlA, "Sort", SORT_OPTIONS, lambda _v: self.applyFilters(), width=214, height=42, fill=CTA_ALT)
        self.sortChip.pack(side="right", padx=(8, 0))
        self.landChip = CycleChip(ctrlA, "Land", ["All lands"], lambda _v: self.applyFilters(), width=214, height=42, fill=SKY_BG)
        self.landChip.pack(side="right", padx=(8, 0))
        self.searchCard, self.searchEntry, self.getQuery, self.clearQuery = makeSearchBox(
            ctrlA, "Search ride or land...", lambda _q: self.applyFilters(), lambda _q: self.applyFilters(notifyEmpty=True)
        )
        self.searchCard.pack(side="left", fill="x", expand=True)

        ctrlB = tk.Frame(self, bg=PAGE_BG)
        ctrlB.pack(fill="x", pady=(0, 6))
        # Only one status filter is active, but it can be combined with a land or search.
        self.statusChips = {}
        for key, lbl, col in (("all", "All", CTA_ACTIVE), ("open", "Open", WAIT_SHORT),
                              ("short", "Short <=10m", WAIT_SHORT), ("closed", "Closed", CTA_ALT)):
            chip = StickerChip(ctrlB, lbl, lambda k=key: self.setStatusMode(k), selected=(key == "all"), activeFill=col, height=36)
            chip.pack(side="left", padx=(0, 6))
            self.statusChips[key] = chip
        StickerChip(ctrlB, "Clear", self.resetFilters, selected=False, idleFill=CARD_BG, width=78, height=36).pack(side="left", padx=(4, 0))
        self.countLbl = tk.Label(ctrlB, text="Click any ride to add to Day Pass",
                                 font=bodyFont(11, "bold"), bg=PAGE_BG, fg=INK_MUTED, anchor="e")
        self.countLbl.pack(side="right")

        botBar = StickerCard(self, fill=CARD_BG, padX=14, padY=5, radius=12, shadow=3, height=53)
        botBar.pack(side="bottom", fill="x", pady=(6, 0))
        self.tipLbl = tk.Label(botBar.body, text="Click a ride card (or press Enter) to add it to your Day Pass.",
                               font=bodyFont(11, "bold"), bg=CARD_BG, fg=INK, anchor="w")
        self.tipLbl.configure(width=1)
        self.tipLbl.pack(side="left", fill="x", expand=True)
        StickerButton(botBar.body, "View Day Pass", lambda: self.app.showPage("pass"),
                      fill=CTA_ACTIVE, width=150, height=36, parentBg=CARD_BG).pack(side="right")

        # A single click adds a ride. Arrow keys only change the selection.
        self.rideList = StickerList(self, rowHeight=66, drawRow=self.drawRideRow, onClick=self.onRideClicked,
                                    onSelect=self.onRideSelected, drawEmpty=self.drawStateCard)
        self.rideList.pack(fill="both", expand=True)
        self.peekBtn = StickerButton(self.rideList, "Peek at closed rides", self.peekClosedRides,
                                     fill=CTA_ACTIVE, width=204, height=38, parentBg=CARD_BG)

    def tickClock(self):
        if self.park:
            self.showTime()
        # Wait for the next minute boundary instead of updating the clock every second.
        self.after(1000 * (60 - datetime.datetime.now().second), self.tickClock)

    def showTime(self):
        p = self.park
        self.parkMeta.configure(text=f"{p.localTime()}  |  {p.country}  |  {fitText(p.groupName, 29)}")

    def loadPark(self, park):
        self.park = park
        self.showClosedList = False
        self.lastError = ""
        self.parkTitle.configure(text=fitText(park.name, 42))
        self.showTime()
        # Clear the last park's rides and saved time before starting the next request.
        self.rides = []
        self.filteredRides = []
        self.setCacheBanner(False)
        self.countLbl.configure(text="Loading...")
        self.sumSync.configure(text="")
        for chip in self.sumTags:
            chip.setVisual(text="--")
        self.updateBoard()
        self.tipLbl.configure(text="Click a ride card (or press Enter) to add it to your Day Pass.")
        self.updateFavButton()
        # A land selected in one park may not exist in the next one.
        self.clearQuery()
        self.statusMode = "all"
        self.syncStatusChips()
        self.landChip.setOptions(["All lands"])
        self.sortChip.setSelectedValue(SORT_OPTIONS[0])
        self.refreshLive()

    def refreshLive(self):
        if not self.park or self.loading:
            return
        self.loading = True
        self.app.setFeedStatus("Loading...", CTA_ACTIVE, "rides")
        self.lastError = ""
        self.refreshBtn.setEnabled(False)
        self.refreshBtn.setVisual(text="Loading...")
        self.filteredRides = []
        self.updateBoard()
        # Remember which park asked for these rides in case the user moves on.
        park = self.park

        def worker():
            rides, fromCache, savedAt, err = self.app.client.fetchParkQueues(park.parkId)
            self.app.postUi(lambda: self.finishLoad(park, rides, fromCache, savedAt, err))

        threading.Thread(target=worker, daemon=True).start()

    def finishLoad(self, park, rides, fromCache, savedAt, err):
        self.loading = False
        # If the user switched parks while waiting, fetch the latest choice and skip this reply.
        if self.park and self.park.parkId != park.parkId:
            self.refreshLive()
            return
        self.refreshBtn.setEnabled(True)
        self.refreshBtn.setVisual(text="Refresh (F5)")
        if not self.park:
            return

        self.lastFromCache, self.lastSavedAt = fromCache, savedAt
        # Only show an error page when there is no saved reply to fall back on.
        if err and not fromCache:
            self.rides, self.filteredRides, self.lastError = [], [], err
            self.tipLbl.configure(text="Press F5 to retry, or choose All parks.")
            self.countLbl.configure(text="No data")
            self.setCacheBanner(False)
            self.app.setFeedStatus("Offline error", WAIT_PEAK, "rides")
            self.sumSync.configure(text="Unavailable")
            for chip in self.sumTags:
                chip.setVisual(text="--")
            self.updateBoard()
            messagebox.showerror("Queue-Times Error", f"Could not load wait times for {park.name}:\n{err}")
            return

        self.rides = rides
        # A set gives each land one place in the filter even if it has many rides.
        lands = ["All lands"] + sorted({r.landName for r in rides})
        self.landChip.setOptions(lands, self.landChip.get())
        # Show when the data was saved so a cached wait cannot be mistaken for a live one.
        if fromCache:
            stamp = formatSavedStamp(savedAt)
            # The badge shows the current mode. The banner describes this saved reply.
            self.setCacheBanner(True, f"Saved rides for {park.name} from {stamp} (not live).")
            self.app.setFeedStatus("Cached", CTA_ACTIVE, "rides")
            messagebox.showwarning("Offline Cached Data", f"{err}\n\nShowing cached queues saved at {stamp}.")
        else:
            self.setCacheBanner(False)
            # The API can answer successfully without listing any rides.
            if rides:
                self.app.setFeedStatus("Live feed", WAIT_SHORT, "rides")
            else:
                self.app.setFeedStatus("No ride data", CTA_ACTIVE, "rides")

        self.updateSummary()
        self.tipLbl.configure(text="Select a ride and press Enter to add it to your Day Pass." if rides
                              else "Choose All parks to try another park, or press F5 to check again.")
        self.applyFilters()

    def setCacheBanner(self, show, text=""):
        if show:
            self.cacheLbl.configure(text=text)
            if not self.cacheShown:
                self.cacheCard.pack(fill="x", pady=(0, 8), before=self.summaryCard)
                self.cacheShown = True
        elif self.cacheShown:
            self.cacheCard.pack_forget()
            self.cacheShown = False

    def updateSummary(self):
        # Closed rides would pull the average down because their waits are stored as zero.
        openRides = [r for r in self.rides if r.isOpen]
        nowTxt = datetime.datetime.now().strftime("%H:%M")
        self.sumSync.configure(text=f"Saved {formatSavedStamp(self.lastSavedAt)}" if self.lastFromCache else f"Synced {nowTxt}")
        if not self.park:
            for tag, val in zip(self.sumTags, ("Open: --", "Avg: --", "Peak: --")):
                tag.setVisual(text=val)
            return
        if not self.rides:
            for tag, val in zip(self.sumTags, ("Open: --", "Avg: --", "No rides listed")):
                tag.setVisual(text=val, activeFill=CTA_ALT)
            return
        if openRides:
            avg = round(sum(r.waitTime for r in openRides) / len(openRides))
            peak = max(openRides, key=lambda r: r.waitTime)
            self.sumTags[0].setVisual(text=f"Open: {len(openRides)} / {len(self.rides)}", activeFill=WAIT_SHORT)
            self.sumTags[1].setVisual(text=f"Avg: {avg}m", activeFill=CTA_ACTIVE)
            self.sumTags[2].setVisual(text=f"Peak: {peak.waitTime}m ({fitText(peak.name, 16)})", activeFill=WAIT_PEAK)
        else:
            self.sumTags[0].setVisual(text=f"Open: 0 / {len(self.rides)}", activeFill=WAIT_CLOSED)
            self.sumTags[1].setVisual(text="Avg: --", activeFill=WAIT_CLOSED)
            self.sumTags[2].setVisual(text="All closed", activeFill=CTA_ALT)

    def setStatusMode(self, mode):
        self.statusMode = mode
        self.syncStatusChips()
        self.applyFilters()

    def syncStatusChips(self):
        for key, chip in self.statusChips.items():
            chip.setVisual(selected=(key == self.statusMode))

    def resetFilters(self):
        self.clearQuery()
        self.statusMode = "all"
        self.syncStatusChips()
        self.landChip.setSelectedValue("All lands")
        self.sortChip.setSelectedValue(SORT_OPTIONS[0])
        self.applyFilters()

    # Clear any old filters before showing the full list of closed rides.
    def peekClosedRides(self):
        self.showClosedList = True
        self.clearQuery()
        self.landChip.setSelectedValue("All lands")
        self.setStatusMode("closed")
        self.rideList.focus_set()

    def applyFilters(self, notifyEmpty=False):
        if self.loading:
            return
        if not self.park or not self.rides:
            self.countLbl.configure(text="No rides")
            self.filteredRides = []
            self.updateBoard()
            return
        # Give an all-closed park its own message and let the user reveal the rides.
        if sum(1 for r in self.rides if r.isOpen) == 0 and not self.showClosedList and self.statusMode != "closed":
            self.filteredRides = []
            self.countLbl.configure(text=f"0 of {len(self.rides)} rides open")
            self.tipLbl.configure(text="Choose Peek to see the rides listed as closed.")
            self.updateBoard()
            return

        q, land = self.getQuery().lower(), self.landChip.get()
        # Apply the land, status and search together so each result matches all three.
        rows = [
            r for r in self.rides
            if (land == "All lands" or r.landName == land)
            and (self.statusMode != "open" or r.isOpen)
            and (self.statusMode != "short" or (r.isOpen and r.waitTime <= 10))
            and (self.statusMode != "closed" or not r.isOpen)
            and (not q or q in f"{r.name} {r.landName}".lower())
        ]

        sortBy = self.sortChip.get()
        if sortBy == "Wait high-low":
            # Sort open rides first. For equal waits, use the ride name to break the tie.
            rows.sort(key=lambda r: (not r.isOpen, -r.waitTime, r.name.lower()))
        elif sortBy == "Wait low-high":
            rows.sort(key=lambda r: (not r.isOpen, r.waitTime, r.name.lower()))
        elif sortBy == "Ride A-Z":
            rows.sort(key=lambda r: r.name.lower())
        else:
            rows.sort(key=lambda r: (r.landName.lower(), not r.isOpen, -r.waitTime))

        self.tipLbl.configure(text="Select a ride and press Enter to add it to your Day Pass.")
        self.filteredRides = rows
        self.countLbl.configure(text=f"Showing {len(rows)} of {len(self.rides)} rides")
        self.updateBoard()
        if notifyEmpty and not rows:
            messagebox.showwarning("No Matching Rides", "No rides matched your search or filter settings.")

    def updateBoard(self):
        # Remove the Peek button when a new list takes over the canvas.
        if self.peekBtnWin is not None:
            self.rideList.delete(self.peekBtnWin)
            self.peekBtnWin = None
        self.rideList.setItems(self.filteredRides)

    def drawRideRow(self, canvas, x1, y1, x2, y2, ride, selected, hovered):
        drawStickerBox(canvas, x1, y1, x2 - 4, y2, r=13, fill=CARD_HOVER if (selected or hovered) else CARD_BG, shadow=3)
        # Use the same wait category for the word, colour and mascot expression.
        tierCol, word, mood, _, _ = WAIT_TIERS[ride.waitTier()]
        cy = (y1 + y2) // 2

        bx2 = x2 - 14
        bx1 = bx2 - 94
        onPass = self.park is not None and self.app.isOnPass(self.park.parkId, ride.rideId)
        drawRoundedRect(canvas, bx1, cy - 15, bx2, cy + 15, r=10,
                        fill=WAIT_SHORT if onPass else SKY_BG, outline=INK, width=2)
        canvas.create_text((bx1 + bx2) // 2, cy, text="On pass" if onPass else "+ Pass", fill=INK, font=headingFont(11))

        px2 = bx1 - 12
        px1 = px2 - 210
        drawRoundedRect(canvas, px1, cy - 21, px2, cy + 21, r=13, fill=tierCol, outline=INK, width=2)
        drawMascot(canvas, px1 + 27, cy + 2, 35, mood=mood, hatFill=CARD_BG)
        waitLbl = f"{ride.waitTime}m  |  {word}" if ride.isOpen else "Closed"
        canvas.create_text(px1 + 54, cy, text=waitLbl, anchor="w", fill=INK, font=headingFont(11))

        # Keep enough room for the wait and pass badges beside long ride names.
        textSpace = max(140, px1 - (x1 + 24))
        canvas.create_text(x1 + 18, cy - 12, text=fitWidth(canvas, ride.name, headingFont(13), textSpace),
                           anchor="w", fill=INK, font=headingFont(13))
        meta = f"{ride.landName}  |  Updated {ride.updatedText()}"
        canvas.create_text(x1 + 18, cy + 13, text=fitWidth(canvas, meta, bodyFont(12), textSpace),
                           anchor="w", fill=INK_MUTED, font=bodyFont(12))

    def drawStateCard(self, canvas, w, h):
        cw, ch = min(520, w - 40), min(280, h - 24)
        x1, y1, cx = (w - cw) // 2, (h - ch) // 2, w // 2
        drawStickerBox(canvas, x1, y1, x1 + cw, y1 + ch, r=18, fill=CARD_BG, shadow=5)

        # Explain why the list is empty so the user knows whether to retry or change filters.
        showPeek = False
        if self.loading:
            mood, title, sub = "happy", "Checking live wait times...", "Fetching park data from Queue-Times.com"
        elif not self.park:
            mood, title, sub = "happy", "Pick a park first", "Open Home and choose any theme park to see its rides."
        elif self.lastError:
            mood, title, sub = "worried", "Could not reach Queue-Times", self.lastError
        elif not self.rides:
            mood, title = "worried", "No ride data"
            sub = "No rides in this result. Try F5 later or choose another park."
        elif not any(r.isOpen for r in self.rides) and not self.showClosedList and self.statusMode != "closed":
            mood, showPeek = "asleep", True
            if self.lastFromCache:
                title = "All rides were closed"
                sub = f"The saved list shows {len(self.rides)} closed rides. Refresh to check again."
            else:
                title = f"{fitText(self.park.name, 28)} is asleep"
                sub = f"0 of {len(self.rides)} rides are open right now ({self.park.timezone})."
        else:
            mood, title, sub = "worried", "No rides match your filters", "Try another search word or click Clear."

        # Leave room below the message for Peek when every ride is closed.
        space = ch - (46 if showPeek else 0)
        if space >= 105:
            drawMascot(canvas, cx, y1 + space * 0.28, min(92, space * 0.36), mood=mood)
        canvas.create_text(cx, y1 + (space * 0.61 if space >= 105 else 18), text=title, fill=INK, font=headingFont(15))
        canvas.create_text(cx, y1 + (space * 0.61 + 28 if space >= 105 else 46), text=sub, fill=INK_MUTED, font=bodyFont(11), width=cw - 48, justify="center")
        if showPeek:
            self.peekBtnWin = canvas.create_window(cx, y1 + ch - 24, window=self.peekBtn, anchor="center")

    def onRideSelected(self, ride):
        self.tipLbl.configure(text=f"{ride.name} ({ride.landName}) - {ride.waitText()}  |  Press Enter or click to add.")

    def onRideClicked(self, ride):
        # Redraw the badge only if the user actually added the ride.
        if self.park and self.app.addRideToPass(self.park, ride):
            self.rideList.redraw()
            self.tipLbl.configure(text=f"Added {ride.name} to your Day Pass.")

    def toggleFav(self):
        if not self.park:
            messagebox.showinfo("No Park Open", "Pick a theme park first to pin it as a favourite.")
            return
        self.app.toggleFavouritePark(self.park)
        self.updateFavButton()

    def updateFavButton(self):
        pinned = self.park is not None and self.app.isFavourite(self.park.parkId)
        self.favBtn.setVisual(text="Pinned" if pinned else "Pin fav", fill=CTA_ACTIVE if pinned else CARD_BG)