import math

from theme import CARD_BG, CTA_ACTIVE, CTA_ALT, CTA_PRIMARY, INK, PAGE_BG, SKY_BG, WAIT_BUSY, WAIT_SHORT


def drawCloud(canvas, cx, cy, s):
    # Overlap three circles to make a cloud, then cover the lines where they meet.
    puffs = [(-18, 4, 13), (0, -4, 17), (18, 4, 13)]
    for dx, dy, r in puffs:
        canvas.create_oval(cx + (dx - r) * s, cy + (dy - r) * s,
                           cx + (dx + r) * s, cy + (dy + r) * s, fill=CARD_BG, outline=INK, width=2)
    canvas.create_rectangle(cx - 24 * s, cy + 4 * s, cx + 24 * s, cy + 17 * s, fill=CARD_BG, outline="")
    for dx, dy, r in puffs:
        canvas.create_oval(cx + (dx - r + 2) * s, cy + (dy - r + 2) * s,
                           cx + (dx + r - 2) * s, cy + (dy + r - 2) * s, fill=CARD_BG, outline="")
    canvas.create_line(cx - 22 * s, cy + 17 * s, cx + 22 * s, cy + 17 * s, fill=INK, width=2)


def drawFerrisWheel(canvas, cx, cy, r):
    canvas.create_line(cx - r * 0.52, cy + r * 1.18, cx, cy, fill=INK, width=3)
    canvas.create_line(cx + r * 0.52, cy + r * 1.18, cx, cy, fill=INK, width=3)
    canvas.create_line(cx - r * 0.36, cy + r * 0.85, cx + r * 0.36, cy + r * 0.85, fill=INK, width=2)
    cols = (CTA_PRIMARY, CTA_ACTIVE, CTA_ALT, CARD_BG)
    # Eight spokes sit 45 degrees apart. The seats use the same angles.
    for i in range(8):
        ang = math.radians(i * 45)
        canvas.create_line(cx, cy, cx + math.cos(ang) * r, cy + math.sin(ang) * r, fill=INK, width=2)
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=INK, width=3)
    canvas.create_oval(cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72, outline=INK, width=2)
    for i in range(8):
        ang = math.radians(i * 45)
        gx, gy = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        canvas.create_oval(gx - 5, gy - 5, gx + 5, gy + 6, fill=cols[i % 4], outline=INK, width=2)
    canvas.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill=CTA_ACTIVE, outline=INK, width=2)


def drawCoaster(canvas, x1, x2, baseY, peakH):
    # Place the peaks as fractions of the track width so the coaster stretches with the window.
    span = x2 - x1
    pts = [
        x1, baseY, x1 + span * 0.16, baseY - peakH * 0.48,
        x1 + span * 0.34, baseY - peakH, x1 + span * 0.54, baseY - peakH * 0.34,
        x1 + span * 0.74, baseY - peakH * 0.76, x1 + span * 0.90, baseY - peakH * 0.28, x2, baseY,
    ]
    # Draw the supports first so their tops sit behind the track.
    for frac, hFrac in ((0.18, 0.44), (0.34, 0.95), (0.54, 0.33), (0.74, 0.72), (0.88, 0.30)):
        sx = x1 + span * frac
        canvas.create_line(sx, baseY + 8, sx, baseY - peakH * hFrac, fill=INK, width=2)
    canvas.create_line(*pts, smooth=True, fill=INK, width=6)
    canvas.create_line(*pts, smooth=True, fill=CTA_PRIMARY, width=3)
    for idx, col in enumerate((CTA_ACTIVE, CTA_PRIMARY, CTA_ALT)):
        tx = x1 + span * (0.29 + idx * 0.048)
        ty = baseY - peakH * (0.88 + (0.08 if idx == 1 else 0.0)) - 7
        canvas.create_rectangle(tx - 6, ty - 5, tx + 6, ty + 3, fill=col, outline=INK, width=2)
        canvas.create_oval(tx - 4, ty + 2, tx - 1, ty + 5, fill=INK, outline="")
        canvas.create_oval(tx + 1, ty + 2, tx + 4, ty + 5, fill=INK, outline="")


def drawHeaderScene(canvas, x, y, w, h):
    cw = max(canvas.winfo_width(), x + w + 10)
    ch = max(canvas.winfo_height(), y + h + 10)
    canvas.create_rectangle(x, y, x + w, y + h, fill=SKY_BG, outline="")

    # Anchor the sun and rides to the banner width as the window grows.
    sunX, sunY = x + int(w * 0.68), y + int(h * 0.29)
    for i in range(8):
        ang = math.radians(i * 45)
        canvas.create_line(sunX + math.cos(ang) * 14, sunY + math.sin(ang) * 14,
                           sunX + math.cos(ang) * 20, sunY + math.sin(ang) * 20, fill=INK, width=2)
    canvas.create_oval(sunX - 11, sunY - 11, sunX + 11, sunY + 11, fill=CTA_ACTIVE, outline=INK, width=2)

    drawCloud(canvas, x + int(w * 0.27), y + int(h * 0.28), 0.72)
    drawCloud(canvas, x + int(w * 0.55), y + int(h * 0.24), 0.62)
    drawCloud(canvas, x + int(w * 0.89), y + int(h * 0.25), 0.62)

    canvas.create_oval(x - int(w * 0.06), y + int(h * 0.56),
                       x + int(w * 0.64), y + int(h * 1.72), fill=CTA_ACTIVE, outline=INK, width=2)
    drawCoaster(canvas, x + int(w * 0.26), x + int(w * 0.62), y + h - 6, int(h * 0.62))
    drawFerrisWheel(canvas, x + int(w * 0.80), y + int(h * 0.57), min(34, int(h * 0.43)))
    canvas.create_oval(x + int(w * 0.34), y + int(h * 0.66),
                       x + int(w * 1.12), y + int(h * 1.78), fill=WAIT_SHORT, outline=INK, width=2)
    canvas.create_oval(x - int(w * 0.12), y + int(h * 0.74),
                       x + int(w * 0.44), y + int(h * 1.68), fill=WAIT_SHORT, outline=INK, width=2)

    buntCols = (CTA_PRIMARY, CTA_ACTIVE, CTA_ALT, WAIT_SHORT)
    bx1, bx2 = x + int(w * 0.62), x + w - 12
    canvas.create_line(bx1, y + 3, (bx1 + bx2) // 2, y + 13, bx2, y + 3, smooth=True, fill=INK, width=2)
    for i in range(7):
        # The middle flags hang lower than the ones at the ends of the string.
        t = (i + 0.5) / 7
        px, py = bx1 + (bx2 - bx1) * t, y + 3 + 4 * t * (1 - t) * 10
        canvas.create_polygon(px - 6, py, px + 6, py, px, py + 10, fill=buntCols[i % 4], outline=INK, width=2)

    # Cover the parts of the hills that stick out before drawing the frame.
    canvas.create_rectangle(0, 0, cw, y, fill=PAGE_BG, outline="")
    canvas.create_rectangle(0, y + h, cw, ch, fill=PAGE_BG, outline="")
    canvas.create_rectangle(0, 0, x, ch, fill=PAGE_BG, outline="")
    canvas.create_rectangle(x + w, 0, cw, ch, fill=PAGE_BG, outline="")
    canvas.create_rectangle(x + 4, y + h, x + w + 4, y + h + 4, fill=INK, outline="")
    canvas.create_rectangle(x + w, y + 4, x + w + 4, y + h + 4, fill=INK, outline="")
    canvas.create_rectangle(x, y, x + w, y + h, outline=INK, width=2)


def drawMascot(canvas, cx, cy, size, mood="happy", hatFill=None):
    # Scale the face from one radius so the same mascot fits a badge or a large card.
    r = max(11, size / 2.0)
    lw = 2 if size < 56 else 3
    sh = 2 if size < 56 else 4

    canvas.create_oval(cx - r + sh, cy - r * 0.88 + sh, cx + r + sh, cy + r * 0.88 + sh, fill=INK, outline="")
    # Leave the feet off small badges so there is still room for the face.
    if size >= 46:
        for side in (-1, 1):
            fx = cx + side * r * 0.42
            canvas.create_oval(fx - r * 0.18, cy + r * 0.70, fx + r * 0.18, cy + r * 0.98,
                               fill=CTA_ACTIVE, outline=INK, width=lw)

    capCol = hatFill or (CTA_ALT if mood == "asleep" else (CTA_PRIMARY if mood == "worried" else SKY_BG))
    if mood == "asleep":
        canvas.create_polygon(cx - r * 0.56, cy - r * 0.62, cx + r * 0.12, cy - r * 1.18,
                              cx + r * 0.64, cy - r * 0.55, fill=capCol, outline=INK, width=lw)
        canvas.create_oval(cx + r * 0.04, cy - r * 1.26, cx + r * 0.24, cy - r * 1.06,
                           fill=CARD_BG, outline=INK, width=max(1, lw - 1))
    else:
        canvas.create_arc(cx - r * 0.52, cy - r * 1.14, cx + r * 0.52, cy - r * 0.34,
                          start=0, extent=180, fill=capCol, outline=INK, width=lw)

    canvas.create_oval(cx - r, cy - r * 0.88, cx + r, cy + r * 0.88, fill=CARD_BG, outline=INK, width=lw)

    cheekR = max(2, r * 0.16)
    # Use the same distance on each side of the centre to line up the cheeks.
    for side in (-1, 1):
        chx, chy = cx + side * r * 0.52, cy + r * 0.14
        canvas.create_oval(chx - cheekR, chy - cheekR * 0.75, chx + cheekR, chy + cheekR * 0.75,
                           fill=WAIT_BUSY if mood == "asleep" else CTA_PRIMARY, outline="")

    eyeX, eyeY, eyeR = r * 0.34, cy - r * 0.10, max(2, r * 0.14)
    # Change the eyes and mouth to show the wait even without the colour.
    if mood == "happy":
        for side in (-1, 1):
            ex = cx + side * eyeX
            canvas.create_oval(ex - eyeR, eyeY - eyeR, ex + eyeR, eyeY + eyeR, fill=INK, outline="")
            if size >= 40:
                canvas.create_oval(ex - eyeR * 0.45, eyeY - eyeR * 0.55,
                                   ex + eyeR * 0.1, eyeY - eyeR * 0.05, fill=CARD_BG, outline="")
        canvas.create_arc(cx - r * 0.28, cy - r * 0.02, cx + r * 0.28, cy + r * 0.40,
                          start=200, extent=140, style="arc", outline=INK, width=lw)
        # Save the extra sparkle for large drawings where it will be easy to see.
        if size >= 52:
            for sx, sy in ((cx + r * 1.12, cy - r * 0.75), (cx - r * 1.12, cy - r * 0.55)):
                canvas.create_line(sx - 5, sy, sx + 5, sy, fill=INK, width=2)
                canvas.create_line(sx, sy - 5, sx, sy + 5, fill=INK, width=2)
    elif mood == "worried":
        for side in (-1, 1):
            ex = cx + side * eyeX
            canvas.create_oval(ex - eyeR * 1.1, eyeY - eyeR * 1.1, ex + eyeR * 1.1, eyeY + eyeR * 1.1,
                               fill=CARD_BG, outline=INK, width=max(1, lw - 1))
            canvas.create_oval(ex - eyeR * 0.45, eyeY - eyeR * 0.45, ex + eyeR * 0.45, eyeY + eyeR * 0.45,
                               fill=INK, outline="")
            canvas.create_line(ex - side * eyeR * 1.1, eyeY - eyeR * 1.9,
                               ex + side * eyeR * 1.1, eyeY - eyeR * 1.3, fill=INK, width=max(1, lw - 1))
        canvas.create_line(cx - r * 0.28, cy + r * 0.30, cx - r * 0.09, cy + r * 0.18,
                           cx + r * 0.09, cy + r * 0.30, cx + r * 0.28, cy + r * 0.18,
                           smooth=True, fill=INK, width=lw)
        dx, dy, dr = cx + r * 0.78, cy - r * 0.45, max(3, r * 0.18)
        canvas.create_polygon(dx, dy - dr * 1.4, dx - dr, dy + dr * 0.3, dx + dr, dy + dr * 0.3,
                              fill=SKY_BG, outline=INK, width=max(1, lw - 1))
        canvas.create_oval(dx - dr, dy - dr * 0.3, dx + dr, dy + dr * 1.1,
                           fill=SKY_BG, outline=INK, width=max(1, lw - 1))
    else:
        for side in (-1, 1):
            ex = cx + side * eyeX
            canvas.create_arc(ex - eyeR * 1.3, eyeY - eyeR * 0.7, ex + eyeR * 1.3, eyeY + eyeR * 1.2,
                              start=195, extent=150, style="arc", outline=INK, width=lw)
        canvas.create_oval(cx - r * 0.10, cy + r * 0.18, cx + r * 0.10, cy + r * 0.36, fill=INK, outline="")
        zSize = max(7, int(r * 0.38))
        canvas.create_text(cx + r * 0.92, cy - r * 0.62, text="z", fill=INK, font=("Trebuchet MS", zSize, "bold"))
        if size >= 46:
            canvas.create_text(cx + r * 1.22, cy - r * 0.95, text="Z", fill=INK, font=("Trebuchet MS", zSize + 3, "bold"))
