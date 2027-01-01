import datetime
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from illustrations import drawMascot
from models import ATTRIBUTION_URL, formatDuration, formatSavedStamp
from theme import (
    CARD_BG, CARD_HOVER, CTA_ACTIVE, CTA_ALT, CTA_PRIMARY, INK, INK_MUTED, PAGE_BG,
    SKY_BG, WAIT_PEAK, WAIT_SHORT, WAIT_TIERS, bodyFont, fitText, fitWidth, headingFont,
)
from ui import StickerButton, StickerCard, StickerChip, StickerList, drawRoundedRect, drawStickerBox


def stopTier(item):
    # A saved stop is a dictionary, so read its status before checking the wait.
    if not item.get("isOpen", False):
        return "closed"
    w = int(item.get("waitTime", 0))
    if w <= 10:
        return "short"
    if w <= 35:
        return "open"
    if w <= 55:
        return "busy"
    return "peak"


class PassPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=PAGE_BG)
        self.app = app
        # Keep one running total per stop so each ticket can show the wait so far.
        self.cumulative = []
        self.buildUi()

    def buildUi(self):
        hdr = tk.Frame(self, bg=PAGE_BG)
        hdr.pack(fill="x", pady=(0, 6))
        titleCol = tk.Frame(hdr, bg=PAGE_BG)
        titleCol.pack(side="left", fill="x", expand=True)
        tk.Label(titleCol, text="Day Pass ticket", font=headingFont(18),
                 bg=PAGE_BG, fg=INK, anchor="w").pack(anchor="w")
        self.notice = tk.Label(titleCol, text="Saved waits can change. Press F5 to update them.",
                               font=bodyFont(12), bg=PAGE_BG, fg=INK_MUTED, anchor="w")
        self.notice.pack(anchor="w")
        StickerButton(hdr, "Export .txt", self.exportTxt, fill=CTA_PRIMARY, width=116, height=40).pack(side="right")

        self.refreshBtn = StickerButton(hdr, "Refresh waits (F5)", self.refreshWaits,
                                        fill=SKY_BG, width=184, height=40)
        self.refreshBtn.pack(side="right", padx=8)

        # Separate time spent queuing from the longer estimate for the whole visit.
        sumCard = StickerCard(self, fill=CARD_BG, padX=12, padY=5, radius=12, shadow=3, height=50)
        sumCard.pack(fill="x", pady=(0, 6))
        self.sumStops = StickerChip(sumCard.body, "Stops: 0", None, selected=True, activeFill=SKY_BG,
                                    width=108, height=33, parentBg=CARD_BG)
        self.sumStops.pack(side="left", padx=(0, 8))
        self.sumWait = StickerChip(sumCard.body, "Queue: 0 mins", None, selected=True, activeFill=CTA_ACTIVE,
                                   width=156, height=33, parentBg=CARD_BG)
        self.sumWait.pack(side="left", padx=(0, 8))
        self.sumVisit = StickerChip(sumCard.body, "Visit (+12m/stop): 0 mins", None, selected=True, activeFill=WAIT_SHORT,
                                    width=250, height=33, parentBg=CARD_BG)
        self.sumVisit.pack(side="left", padx=(0, 8))
        self.sumShort = tk.Label(sumCard.body, text="", font=bodyFont(11, "bold"), bg=CARD_BG, fg=INK_MUTED, anchor="e")
        self.sumShort.pack(side="right")

        # Manual moves let the user adjust the order after sorting by wait.
        actRow = tk.Frame(self, bg=PAGE_BG)
        actRow.pack(fill="x", pady=(0, 6))
        StickerButton(actRow, "Shortest first", self.sortShortestFirst, fill=WAIT_SHORT, width=146, height=38).pack(side="left", padx=(0, 8))
        StickerButton(actRow, "Move up", lambda: self.moveStop(-1), fill=CARD_BG, width=100, height=38).pack(side="left", padx=(0, 6))
        StickerButton(actRow, "Move down", lambda: self.moveStop(1), fill=CARD_BG, width=122, height=38).pack(side="left", padx=(0, 6))
        StickerButton(actRow, "Clear pass", self.clearPass, fill=WAIT_PEAK, width=116, height=38).pack(side="right")
        StickerButton(actRow, "Remove stop", self.removeSelected, fill=CTA_ALT, width=136, height=38).pack(side="right", padx=(0, 8))

        # Keep the chosen stop's park within reach even on a long ticket.
        botBar = StickerCard(self, fill=CARD_BG, padX=14, padY=6, radius=12, shadow=3, height=55)
        botBar.pack(side="bottom", fill="x", pady=(6, 0))
        self.selLbl = tk.Label(botBar.body, text="Click any ticket stop to reorder, remove, or open its park.",
                               font=bodyFont(11, "bold"), bg=CARD_BG, fg=INK, anchor="w")
        self.selLbl.configure(width=1)
        self.selLbl.pack(side="left", fill="x", expand=True)
        StickerButton(botBar.body, "Open stop's park", self.openSelectedPark, fill=SKY_BG,
                      width=166, height=36, parentBg=CARD_BG).pack(side="right")

        self.stopList = StickerList(self, rowHeight=68, drawRow=self.drawTicketRow,
                                    onSelect=self.onStopSelected, onDoubleClick=lambda _s: self.openSelectedPark(),
                                    drawEmpty=self.drawEmptyState)
        self.stopList.pack(fill="both", expand=True)

    def refreshWaits(self):
        if not self.refreshBtn.enabled:
            return
        if not self.app.dayPlan:
            self.notice.configure(text="Add a ride before refreshing.")
            return
        # Keep references to the original stops so edits during a refresh are safe.
        snapshot = list(self.app.dayPlan)
        # Request each park once, even if the ticket has several of its rides.
        parkIds = dict.fromkeys(stop["parkId"] for stop in snapshot)
        self.refreshBtn.setEnabled(False)
        self.notice.configure(text="Checking current waits...")

        def worker():
            fresh = {}
            for parkId in parkIds:
                rides, cached, stamp, error = self.app.client.fetchParkQueues(parkId)
                # A cached reply may be older than the ticket, so only collect fresh times.
                if not cached and not error:
                    for ride in rides:
                        fresh[parkId, ride.rideId] = (ride, stamp)
            self.app.postUi(lambda: self.finishRefresh(snapshot, fresh))

        threading.Thread(target=worker, daemon=True).start()

    def finishRefresh(self, snapshot, fresh):
        updated = kept = 0
        for stop in self.app.dayPlan:
            # Skip stops added since the request and leave removed stops out of the ticket.
            if not any(stop is old for old in snapshot):
                continue
            match = fresh.get((stop["parkId"], stop["rideId"]))
            # If the ride is missing, keep the old wait and label it as earlier.
            stop["stale"] = not match
            if match:
                ride, stamp = match
                stop.update(waitTime=ride.waitTime, isOpen=ride.isOpen, savedAt=stamp, cached=False)
                updated += 1
            else:
                kept += 1
        self.app.saveUserSaved()
        self.refreshBtn.setEnabled(True)
        self.refreshView()
        self.notice.configure(text=f"Updated {updated} stops. Kept earlier waits for {kept} unavailable stops.")

    @staticmethod
    def source(item):
        # Use the same source and timestamp on the ticket and in the exported file.
        label = "Earlier" if item.get("stale") else "Cached" if item.get("cached") else "Saved"
        return f"{label} {formatSavedStamp(item.get('savedAt'))}"

    def refreshView(self):
        if self.refreshBtn.enabled:
            self.notice.configure(text="Saved waits can change. Press F5 to update them.")
        stops = self.app.dayPlan
        running = 0
        self.cumulative = []
        openStops = []
        for s in stops:
            # Keep closed rides on the route without adding their old waits to the total.
            w = int(s.get("waitTime", 0)) if s.get("isOpen", False) else 0
            running += w
            self.cumulative.append(running)
            if s.get("isOpen", False):
                openStops.append((w, s.get("rideName", "")))

        # Allow twelve extra minutes per stop for walking and riding. This is an estimate.
        visitMins = running + len(stops) * 12 if stops else 0
        self.sumStops.setVisual(text=f"Stops: {len(stops)}")
        self.sumWait.setVisual(text=f"Queue: {formatDuration(running)}")
        self.sumVisit.setVisual(text=f"Visit (+12m/stop): {formatDuration(visitMins)}")
        if openStops:
            bestW, bestName = min(openStops, key=lambda x: x[0])
            self.sumShort.configure(text=f"Quickest: {fitText(bestName, 24)} ({bestW}m)")
        else:
            self.sumShort.configure(text="All stops closed" if stops else "Add rides from the Rides tab")

        # Keep the ticket number with the stop so scrolling never renumbers it.
        indexed = list(enumerate(stops))
        self.stopList.setItems(indexed, resetScroll=False, keepSelection=True)
        if indexed:
            self.stopList.moveSelection(0)
        if 0 <= self.stopList.selectedIdx < len(indexed):
            self.onStopSelected(indexed[self.stopList.selectedIdx])
        else:
            self.onStopSelected(None)

    def drawTicketRow(self, canvas, x1, y1, x2, y2, entry, selected, hovered):
        idx, item = entry
        bg = CARD_HOVER if (selected or hovered) else CARD_BG
        drawStickerBox(canvas, x1, y1, x2 - 4, y2, r=13, fill=bg, shadow=3)

        cy = (y1 + y2) // 2
        tearX = x1 + 64
        # A dashed line and two cut-outs make the left side look like a tear-off stub.
        drawRoundedRect(canvas, x1 + 2, y1 + 2, tearX, y2 - 2, r=10, fill=CTA_ACTIVE, outline="")
        canvas.create_line(tearX, y1 + 6, tearX, y2 - 6, fill=INK, width=2, dash=(4, 4))
        canvas.create_oval(tearX - 6, y1 - 6, tearX + 6, y1 + 6, fill=PAGE_BG, outline=INK, width=2)
        canvas.create_oval(tearX - 6, y2 - 6, tearX + 6, y2 + 6, fill=PAGE_BG, outline=INK, width=2)
        canvas.create_text((x1 + tearX) // 2, cy, text=f"#{idx + 1:02d}", fill=INK, font=headingFont(13))

        tierCol, word, mood, _, _ = WAIT_TIERS[stopTier(item)]
        # The total here includes this ride and all earlier open rides.
        cumMins = self.cumulative[idx] if idx < len(self.cumulative) else 0
        cumX = x2 - 58
        canvas.create_text(cumX, cy - 10, text="Total", fill=INK_MUTED, font=bodyFont(11))
        canvas.create_text(cumX, cy + 11, text=f"{cumMins}m", fill=INK, font=headingFont(11))

        px2 = x2 - 108
        px1 = px2 - 196
        drawRoundedRect(canvas, px1, cy - 20, px2, cy + 20, r=12, fill=tierCol, outline=INK, width=2)
        drawMascot(canvas, px1 + 26, cy + 1, 33, mood=mood, hatFill=CARD_BG)
        isOpen = bool(item.get("isOpen", False))
        waitLbl = f"{int(item.get('waitTime', 0))}m  |  {word}" if isOpen else "Closed"
        canvas.create_text(px1 + 52, cy, text=waitLbl, anchor="w", fill=INK, font=headingFont(11))

        textX = tearX + 16
        textSpace = max(130, px1 - textX - 12)
        canvas.create_text(textX, cy - 12, text=fitWidth(canvas, item.get("rideName", ""), headingFont(13), textSpace),
                           anchor="w", fill=INK, font=headingFont(13))
        meta = f"{self.source(item)}  |  {item['parkName']}  |  {item['landName']}"
        canvas.create_text(textX, cy + 13, text=fitWidth(canvas, meta, bodyFont(12), textSpace),
                           anchor="w", fill=INK_MUTED, font=bodyFont(12))

    def drawEmptyState(self, canvas, w, h):
        cw, ch = min(490, w - 40), min(250, h - 24)
        x1, y1, cx = (w - cw) // 2, (h - ch) // 2, w // 2
        drawStickerBox(canvas, x1, y1, x1 + cw, y1 + ch, r=18, fill=CARD_BG, shadow=5)
        drawMascot(canvas, cx, y1 + ch * 0.33, min(90, ch * 0.36), mood="happy")
        canvas.create_text(cx, y1 + ch * 0.63, text="Your Day Pass is empty", fill=INK, font=headingFont(15))
        canvas.create_text(cx, y1 + ch * 0.80, text="Open the Rides tab and click any ride card to add stops here.",
                           fill=INK_MUTED, font=bodyFont(11), width=cw - 44, justify="center")

    def onStopSelected(self, entry):
        if not entry:
            self.selLbl.configure(text="Click any ticket stop to reorder, remove, or open its park.")
            return
        idx, item = entry
        waitTxt = f"{item.get('waitTime', 0)} mins" if item.get("isOpen") else "Closed"
        self.selLbl.configure(text=f"Stop #{idx + 1:02d}: {item.get('rideName', '')} ({item.get('parkName', '')}) - {waitTxt}")

    def sortShortestFirst(self):
        if len(self.app.dayPlan) < 2:
            messagebox.showinfo("Shortest First", "Add at least two rides to sort your Day Pass.")
            return
        # Keep the same stop selected so Remove still acts on the intended ride.
        selected = self.app.dayPlan[self.stopList.selectedIdx]
        # Put closed rides last so a missing wait cannot make one look quickest.
        self.app.dayPlan.sort(key=lambda x: (not x.get("isOpen", False), int(x.get("waitTime", 0)), x.get("rideName", "").lower()))
        self.stopList.selectedIdx = self.app.dayPlan.index(selected)
        self.app.saveUserSaved()
        self.refreshView()

    def moveStop(self, delta):
        idx = self.stopList.selectedIdx
        newIdx = idx + delta
        if not (0 <= idx < len(self.app.dayPlan)):
            messagebox.showinfo("Select a Stop", "Click a stop on your Day Pass first.")
            return
        if 0 <= newIdx < len(self.app.dayPlan):
            # Move the highlight with the stop so it can be moved again straight away.
            self.app.dayPlan[idx], self.app.dayPlan[newIdx] = self.app.dayPlan[newIdx], self.app.dayPlan[idx]
            self.stopList.selectedIdx = newIdx
            self.app.saveUserSaved()
            self.refreshView()

    def removeSelected(self):
        idx = self.stopList.selectedIdx
        if not (0 <= idx < len(self.app.dayPlan)):
            messagebox.showinfo("Select a Stop", "Click a stop on your Day Pass first.")
            return
        self.app.dayPlan.pop(idx)
        self.app.saveUserSaved()
        # Removing a stop also changes the count in the navigation bar.
        self.app.syncPassBadge()
        self.refreshView()

    def clearPass(self):
        if not self.app.dayPlan:
            messagebox.showinfo("Empty Day Pass", "Your Day Pass is already empty.")
            return
        if messagebox.askyesno("Clear Day Pass?", "Remove all planned rides from your Day Pass?"):
            self.app.dayPlan.clear()
            self.app.saveUserSaved()
            self.app.syncPassBadge()
            self.refreshView()

    def openSelectedPark(self):
        idx = self.stopList.selectedIdx
        if not (0 <= idx < len(self.app.dayPlan)):
            messagebox.showinfo("Select a Stop", "Click a stop on your Day Pass first.")
            return
        # Look up the saved ID again in case the park directory has changed.
        park = self.app.parkMap.get(self.app.dayPlan[idx].get("parkId"))
        if park:
            self.app.openParkRides(park)
        else:
            messagebox.showinfo("Park unavailable", "Refresh the directory on Home and try again.")

    def exportTxt(self, filePath=None):
        if not self.app.dayPlan:
            messagebox.showwarning("Nothing to Export", "Add rides to your Day Pass before exporting.")
            return False
        # The tests supply a path. In the app the user chooses where to save.
        path = filePath or filedialog.asksaveasfilename(
            title="Export Queue Pals Day Pass",
            defaultextension=".txt",
            initialfile=f"queue_pals_day_pass_{datetime.datetime.now().strftime('%Y%m%d')}.txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
        )
        # Closing Save As without choosing a file is a normal cancellation.
        if not path:
            return False

        lines = [
            "QUEUE PALS - DAY PASS ITINERARY",
            f"Exported: {datetime.datetime.now().strftime('%d %b %Y %H:%M')}",
            "-" * 56,
        ]
        totalWait = 0
        for i, item in enumerate(self.app.dayPlan, start=1):
            w = int(item.get("waitTime", 0)) if item.get("isOpen", False) else 0
            totalWait += w
            wTxt = f"{w} mins" if item.get("isOpen", False) else "Closed"
            lines.append(f"{i:02d}. {item.get('rideName', '')}  ({item.get('parkName', '')} - {item.get('landName', '')})")
            # Keep the time beside each wait because a refresh may only update some stops.
            lines.append(f"    {self.source(item)}  |  Wait: {wTxt}  |  Running total: {formatDuration(totalWait)}")
        lines.extend([
            "-" * 56,
            f"Total queue wait: {formatDuration(totalWait)}",
            f"Estimated visit (+12m/stop): {formatDuration(totalWait + len(self.app.dayPlan) * 12)}",
            f"Data powered by Queue-Times.com ({ATTRIBUTION_URL})",
        ])
        try:
            # Use UTF-8 so accented park and ride names survive the export.
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            messagebox.showinfo("Day Pass Exported", f"Saved Day Pass itinerary to:\n{path}")
            return True
        except OSError as err:
            messagebox.showerror("Export Error", f"Could not write file:\n{err}")
            return False