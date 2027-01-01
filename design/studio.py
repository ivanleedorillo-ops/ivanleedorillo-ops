"""After Hours in Bulacan, drawn on a 320 x 88 grid.

From the repository root:
    python -m pip install Pillow resvg-py
    python design/studio.py
"""

from io import BytesIO
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw
from resvg_py import svg_to_bytes

DESIGN = Path(__file__).resolve().parent
OUTPUT = DESIGN.parent / "assets" / "profile"
SIZE = (320, 88)
INK = "#0d1516"
FOREST = "#15382e"
GREEN = "#124c37"
MINT = "#86ddb1"
GOLD = "#eac27c"
CREAM = "#fcf8ed"
BLUE = "#8ccbff"
ROOF = "#21373a"
WOOD = "#885844"
COPPER = "#d77e63"
AMBER = "#f5a858"
SHADE = "#112324"


def landscape(draw):
    rect, line, poly = draw.rectangle, draw.line, draw.polygon
    rng = Random(21)
    # Bands of fading light and the last sun on the undersides of the clouds.
    for y, color in enumerate((
        "#1b2d49", "#1b2d49", "#1f3350", "#1f3350", "#243955",
        "#243955", "#293e57", "#30445e", "#374965", "#404c68",
        "#4b506a", "#56536a", "#64566b", "#74596b", "#865e6c",
        "#9c646b", "#af6c69", "#c87567", COPPER, "#e68d63",
        "#ee9b67", "#f6ad6d", "#faba76", "#fac981", "#fbd48e",
    )):
        rect((0, y, 319, y), color)
    for _ in range(54):
        x, y = rng.randrange(320), rng.randrange(10)
        rect((x, y, x, y), rng.choice(("#58738a", "#899ba7", "#b9b5ac")))
    for x, y in [(34, 3), (98, 8), (203, 3), (265, 6)]:
        line((x - 1, y, x + 1, y), "#80929e")
        line((x, y - 1, x, y + 1), "#80929e")
        rect((x, y, x, y), CREAM)
    # Crescent above the rice fields.
    poly([(18, 4), (16, 5), (15, 8), (16, 10), (18, 11), (21, 10),
          (22, 8), (20, 9), (18, 8), (17, 6)], CREAM)
    for x, y, width in [(2, 15, 36), (71, 12, 49), (117, 18, 27),
                        (188, 13, 54), (254, 17, 47), (302, 9, 23)]:
        line((x, y, x + width, y), "#bc7068")
        line((x + 3, y - 1, x + width - 9, y - 1), "#795969")
        line((x + 8, y - 2, x + width // 2, y - 2), "#69536a")
        line((x + width - 6, y + 1, x + width + 4, y + 1), "#ee956b")
    for x, y, width in [(0, 20, 12), (28, 19, 19), (81, 18, 13),
                        (136, 21, 25), (225, 19, 21), (291, 21, 24)]:
        line((x, y, x + width, y), GOLD)
    # Folded hills, rooflines, and the irrigation channels.
    poly([(0, 23), (9, 24), (18, 22), (23, 23), (38, 26), (48, 22),
          (60, 21), (68, 24), (79, 23), (92, 27), (115, 22), (132, 23),
          (149, 25), (169, 23), (185, 25), (220, 22), (249, 26), (269, 21),
          (283, 24), (292, 23), (305, 19), (320, 22), (320, 88), (0, 88)], "#68566a")
    poly([(0, 25), (12, 27), (20, 25), (35, 29), (47, 26), (63, 27),
          (91, 25), (122, 28), (159, 25), (201, 27), (228, 25), (256, 28),
          (288, 25), (319, 23), (319, 88), (0, 88)], "#3c475a")
    for x in range(0, 320, 3):
        y = rng.randrange(28, 33)
        rect((x, y, x + 3, 40), "#253841")
    for x, y, w in [(2, 29, 13), (19, 31, 11), (35, 29, 14), (53, 31, 15),
                    (76, 30, 12), (296, 27, 13), (310, 29, 10)]:
        rect((x, y + 2, x + w, 40), "#1b2b37")
        poly([(x - 2, y + 2), (x + 2, y - 1), (x + w - 2, y - 1),
              (x + w + 1, y + 2)], "#152331")
        line((x + 2, y - 1, x + w - 2, y - 1), "#855859")
        line((x + 3, y + 5, x + 4, y + 5), GOLD)
        line((x + 8, y + 5, x + 9, y + 5), "#bf7654")
    # Coconut palms behind the rooftops.
    for x, y in [(27, 20), (35, 24), (309, 19)]:
        line((x, y, x - 2, 34), "#1b2b37")
        for dx, dy in [(-7, 2), (-5, -2), (-2, -4), (5, -3), (7, 1), (4, 5), (-3, 6)]:
            line((x, y, x + dx // 2, y + dy // 2 - 1, x + dx, y + dy), "#1b2b37")
            line((x + dx // 2, y + dy // 2, x + dx // 2 + 1, y + dy // 2 + 2), "#1b2b37")
    rect((0, 38, 319, 87), "#26453e")
    for y, color in [(39, "#584e48"), (42, "#3c5146"), (46, "#324f44"),
                     (51, "#223e39"), (57, "#1a322e"), (64, "#152c29")]:
        rect((0, y, 319, y + 5), color)
        for _ in range(45):
            x = rng.randrange(0, 320)
            line((x, y + 3, x + rng.randrange(1, 5), y + rng.randrange(3)),
                 "#44704c")
        line((0, y + 3, 319, y + 3), "#142c2c")
    poly([(25, 38), (32, 38), (38, 43), (34, 43), (47, 50), (40, 50),
          (61, 60), (43, 60), (28, 50), (32, 50), (25, 44), (28, 44)], "#875950")
    for y, x, length in [(39, 27, 5), (41, 29, 5), (43, 27, 8), (45, 31, 6),
                         (48, 34, 8), (49, 38, 7), (51, 35, 8), (54, 40, 5)]:
        line((x, y, x + length, y), GOLD if y < 46 else COPPER)
        line((x + 2, y + 1, x + length + 1, y + 1), "#66464a")
    # A local water tower and sagging wires in silhouette.
    for x in (49, 58):
        line((x, 20, x + (2 if x == 58 else -2), 36), INK, 2)
    for y in (22, 29):
        line((48, y, 59, y + 6), INK)
        line((59, y, 48, y + 6), INK)
    rect((47, 13, 60, 21), SHADE)
    rect((49, 14, 51, 20), "#3a4245")
    poly([(45, 13), (54, 10), (62, 13)], INK)
    line((46, 22, 61, 22), INK)
    line((52, 10, 52, 8), INK)
    line((60, 14, 60, 21), COPPER)
    for x, y in [(7, 19), (73, 16), (295, 13), (313, 18)]:
        rect((x, y, x + 1, 62), INK)
        line((x - 4, y + 2, x + 5, y + 2), INK)
        for dx in (-3, 3):
            line((x + dx, y, x + dx, y + 1), INK)
    for x1, x2, y1, y2 in [(-12, 7, 13, 21), (7, 73, 21, 18), (73, 155, 18, 26),
                           (215, 295, 26, 15), (295, 313, 15, 20), (313, 335, 20, 17)]:
        for x in range(x1, x2 + 1):
            t = (x - x1) / (x2 - x1)
            y = round(y1 + (y2 - y1) * t + 20 * t * (1 - t))
            draw.point((x, y), "#16202c")
            if x1 == 7 or x1 == 295:
                draw.point((x, y + 2), "#16202c")


def facade(draw):
    rect, line, poly = draw.rectangle, draw.line, draw.polygon
    # Corrugated roof, shaded fascia and wide glazed bays.
    rect((57, 31, 308, 77), INK)
    for x, width, height in [(110, 8, 4), (121, 6, 2), (276, 7, 6)]:
        rect((x, 24 - height, x + width, 25), SHADE)
        line((x - 1, 24 - height, x + width + 1, 24 - height), ROOF)
        line((x + 1, 25 - height, x + 1, 23), "#446052")
    poly([(57, 31), (72, 24), (301, 24), (310, 31)], ROOF)
    for x in range(72, 302, 5):
        line((x, 25, x - 3, 29), "#162a2c")
    line((72, 24, 301, 24), "#ae7153")
    for x in (71, 103, 177, 239):
        line((x, 24, x + 14, 24), "#daa071")
    rect((55, 30, 311, 32), SHADE)
    line((55, 30, 311, 30), "#64766a")
    line((55, 32, 311, 32), GREEN)
    rect((63, 34, 305, 75), FOREST)
    for y in range(35, 76, 3):
        line((63, y, 305, y), "#102d27")
    for x in (64, 106, 173, 240, 303):
        rect((x, 33, x + 2, 75), SHADE)
        line((x, 34, x, 75), "#2c5342")
    for left, right, top, mid in [(110, 171, "#1b3541", "#26515b"),
                                  (177, 238, "#684339", "#b37652"),
                                  (244, 301, "#3b3833", "#624937")]:
        rect((left, 35, right, 73), INK)
        rect((left + 2, 37, right - 2, 70), top)
        rect((left + 2, 46, right - 2, 68), mid)
        for x in (left + 4, right - 6):
            rect((x, 37, x + 2, 68), "#16292a")
        line((left + 2, 37, right - 2, 37), WOOD)
        rect((left + 2, 67, right - 2, 71), "#101f21")
        line((left + 2, 70, right - 2, 70), "#44574b")
        rect((left - 1, 73, right + 1, 74), SHADE)
        line((left - 1, 73, right + 1, 73), "#5a7961")
    # Recessed doorway under the hanging sign.
    rect((72, 46, 100, 76), INK)
    rect((74, 47, 98, 75), "#69422e")
    rect((75, 49, 97, 73), GOLD)
    rect((77, 50, 95, 73), "#192d27")
    rect((79, 52, 93, 72), "#543a2b")
    rect((80, 54, 92, 68), "#bd6741")
    rect((81, 55, 91, 67), AMBER)
    rect((82, 56, 90, 67), "#ffce7f")
    line((81, 60, 91, 60), WOOD)
    line((85, 55, 85, 67), WOOD)
    rect((90, 65, 91, 66), CREAM)
    rect((78, 70, 94, 73), "#392d24")
    line((74, 74, 98, 74), AMBER)
    rect((71, 76, 102, 77), "#4b5145")
    line((71, 76, 102, 76), "#bd9161")
    # Stone path lit by the doorway and windows.
    rect((0, 78, 319, 87), "#152627")
    line((0, 78, 319, 78), "#48584b")
    rect((0, 81, 319, 82), INK)
    for x, width, color in [(86, 21, AMBER), (138, 34, "#347073"),
                            (207, 34, "#bb7653"), (273, 30, "#a7653e")]:
        line((x - width // 2, 79, x + width // 2, 79), color)
        line((x - width // 3, 80, x + width // 3, 80), color)
        for y, dx, length in [(83, -7, 12), (84, 3, 6), (85, -9, 4), (87, 0, 4)]:
            line((x + dx, y, x + dx + length, y), color)
    line((79, 79, 93, 79), "#ffdc8d")
    line((83, 83, 87, 83), GOLD)
    line((196, 79, 212, 79), GOLD)


def foliage(draw):
    rect, line, poly = draw.rectangle, draw.line, draw.polygon
    rng = Random(40)
    # Rice stalks, a bicycle, and broad leaves catching the window light.
    for left, right, base in [(0, 43, 66), (0, 31, 73), (307, 320, 69)]:
        for x in range(left, right):
            tip = base - rng.randrange(3, 11)
            line((x, base, x + rng.randrange(-3, 4), tip),
                 rng.choice((INK, "#254b3b", "#386247", "#17382f")))
    for x in (35, 54):
        draw.ellipse((x - 6, 65, x + 6, 77), outline=INK, width=2)
        draw.arc((x - 5, 66, x + 5, 76), 200, 300, fill="#79978b")
        line((x, 66, x, 75), "#36514a")
        line((x - 4, 71, x + 4, 71), "#36514a")
    line((35, 71, 40, 62, 44, 71, 35, 71), "#c99257")
    line((44, 71, 51, 62, 40, 62), "#edb369")
    line((54, 71, 50, 57, 47, 57), INK)
    line((54, 71, 51, 62), GOLD)
    line((39, 59, 40, 62), INK)
    line((37, 59, 42, 59), INK, 2)
    line((47, 57, 50, 57), "#a5b8a5")
    rect((43, 70, 45, 72), INK)
    for x, y, size in [(11, 79, 16), (24, 80, 10), (313, 80, 20), (300, 77, 10),
                       (65, 73, 12), (103, 73, 8), (172, 74, 7), (239, 74, 9)]:
        if 60 <= x <= 260:
            poly([(x - 4, y - 3), (x + 4, y - 3), (x + 3, y + 4),
                  (x - 3, y + 4)], "#784535")
            line((x - 4, y - 3, x + 4, y - 3), "#c17a52")
            line((x - 3, y - 2, x - 3, y + 3), WOOD)
        for i in range(9):
            dx = rng.randrange(-size, size + 1)
            dy = rng.randrange(size // 2, size + 3)
            color = rng.choice((GREEN, "#1a4738", "#285740", "#143829"))
            poly([(x, y - 3), (x + dx // 2 - 2, y - dy // 2),
                  (x + dx, y - dy), (x + dx // 2 + 2, y - dy // 2)], color)
            if i % 3 == 0:
                line((x + dx // 2, y - dy // 2, x + dx, y - dy), "#698c5c")
    for x in range(0, 320):
        if x < 28 or x > 305:
            line((x, 87, x, 87 - rng.randrange(1, 11)), rng.choice((INK, SHADE, "#0f211e")))


def market(draw, tick):
    rect, line, poly = draw.rectangle, draw.line, draw.polygon
    # A wide, cool monitor with an illuminated bezel and a neutral replay.
    rect((116, 40, 161, 63), INK)
    rect((118, 41, 159, 61), "#102733")
    line((117, 40, 160, 40), "#739496")
    for x in range(120, 159, 6):
        line((x, 43, x, 59), "#1b3741")
    for y in (43, 48, 53, 58):
        line((119, y, 158, y), "#1b3741")
    trace = [(119, 50), (124, 53), (127, 51), (131, 46), (133, 47), (135, 48),
             (137, 47), (139, 45), (141, 47), (144, 50), (146, 48), (148, 47),
             (150, 48), (152, 49), (158, 46)]
    cursor = 3 + tick
    for i, y in enumerate((51, 54, 52, 48, 49, 46, 50, 53, 50, 48, 51, 49, 52)):
        x = 120 + 3 * i
        if x <= trace[cursor][0]:
            line((x, y - 3, x, y + 2), "#385b70")
            rect((x - 1, y - 1, x, y + 1), "#42788e")
    line([(119, 55), (125, 52), (129, 54), (135, 50), (141, 53),
          (145, 52), (149, 54), (156, 50), (158, 51)], "#569ebc")
    line(trace, "#396883")
    line(trace[:cursor + 1], BLUE)
    x, y = trace[min(13, cursor)]
    line((x, 43, x, 59), CREAM)
    rect((x - 1, y - 1, x + 1, y + 1), BLUE)
    draw.point((x, y), CREAM)
    rect((136, 64, 141, 66), INK)
    line((131, 66, 146, 66), INK)
    rect((114, 67, 167, 68), WOOD)
    line((114, 67, 167, 67), "#a28c68")
    line((122, 66, 131, 66), "#729ca8")
    # Articulated desk lamp.
    line((164, 66, 167, 54, 163, 49), INK, 2)
    line((162, 66, 167, 66), INK)
    poly([(161, 47), (165, 47), (166, 51), (159, 51)], INK)
    line((159, 51, 164, 51), GOLD)


def office(draw, tick):
    rect, line, poly = draw.rectangle, draw.line, draw.polygon
    # A lit cutaway in the middle bay. Five desks surround a shared worktable.
    poly([(179, 47), (207, 39), (236, 47), (236, 63), (208, 71), (179, 63)], "#d69a68")
    poly([(179, 47), (207, 39), (207, 48), (179, 56)], "#f0ba7d")
    poly([(207, 39), (236, 47), (236, 56), (207, 48)], "#be8159")
    poly([(179, 56), (207, 48), (236, 56), (236, 60), (208, 69),
          (179, 60)], "#c98e62")
    for x in (182, 230):
        rect((x, 49, x + 3, 55), "#8b513e")
        line((x, 50, x + 3, 50), GOLD)
        line((x, 53, x + 3, 53), "#f1c78c")
    line((207, 36, 207, 40), INK)
    poly([(204, 40), (210, 40), (212, 43), (202, 43)], FOREST)
    line((203, 43, 211, 43), CREAM)
    poly([(207, 52), (216, 56), (208, 60), (199, 56)], "#6f4938")
    poly([(207, 51), (216, 55), (208, 59), (199, 55)], GOLD)
    # The five workstations are staggered along the isometric floor.
    for i, (x, y) in enumerate(((194, 49), (187, 56), (207, 64), (227, 56), (220, 49))):
        poly([(x - 7, y), (x, y - 3), (x + 7, y), (x, y + 4)], "#614233")
        poly([(x - 7, y - 1), (x, y - 4), (x + 7, y - 1), (x, y + 2)], "#efb279")
        rect((x - 4, y - 6, x + 4, y - 1), SHADE)
        rect((x - 3, y - 5, x + 3, y - 2), "#326452")
        line((x - 2, y - 4, x + 2, y - 4), "#6ca68d")
        if tick == i * 2:
            rect((x - 3, y - 5, x + 3, y - 2), "#61ad8c")
        elif tick > i * 2:
            rect((x - 3, y - 5, x + 3, y - 2), MINT)
            line((x - 2, y - 4, x, y - 4), CREAM)
        line((x, y, x + 2, y), "#8f6346")
        rect((x - 1, y + 2, x + 1, y + 3), GREEN)
    if tick >= 10:
        # The report unfolds onto the central worktable.
        bottom = min(56, 50 + (tick - 10) * 2)
        rect((203, 49, 212, bottom + 1), WOOD)
        rect((204, 48, 211, bottom), "#ffda84")
        for y in range(50, bottom, 2):
            line((205, y, 208 if y == 54 else 210, y), "#ad6c38")


def download(draw, tick):
    rect, line = draw.rectangle, draw.line
    # A warm, open tray. Each block drops into its own square recess.
    rect((251, 40, 294, 64), INK)
    rect((253, 41, 292, 62), "#2c2b26")
    line((253, 41, 292, 41), "#9b7e5c")
    rect((256, 54, 289, 59), "#996038")
    rect((257, 53, 288, 57), "#553c2a")
    for i, x in enumerate((260, 270, 280)):
        y = 46
        if tick >= i * 3:
            y += min(6, (tick - i * 3 + 1) * 2)
        rect((x, y, x + 6, y + 6), AMBER)
        line((x, y, x + 6, y), GOLD)
        line((x, y, x, y + 5), "#ffdc92")
        line((x + 6, y + 1, x + 6, y + 6), COPPER)
    line((256, 51, 256, 59, 289, 59, 289, 51), GOLD, 2)
    line((257, 60, 288, 60), WOOD)
    if tick >= 9:
        line((269, 46, 272, 49), CREAM, 2)
        if tick > 9:
            length = 3 if tick == 10 else 6
            line((272, 49, 272 + length, 49 - length), CREAM, 2)
    rect((270, 65, 275, 66), INK)
    line((265, 66, 280, 66), INK)
    rect((249, 67, 296, 68), WOOD)
    line((249, 67, 296, 67), "#b58960")
    # A small workstation case and its indicator.
    rect((286, 62, 298, 66), "#172322")
    line((287, 62, 297, 62), "#557363")
    line((295, 64, 296, 64), MINT)


def sign(draw):
    rect, line = draw.rectangle, draw.line
    rect((70, 33, 102, 56), INK)
    rect((71, 34, 101, 55), "#8d6842")
    rect((72, 35, 100, 54), "#153a2d")
    line((72, 34, 100, 34), GOLD)
    line((72, 54, 100, 54), "#0f261e")
    # Snap the original paths to the pixel grid and use the sign's two inks.
    svg = (DESIGN / "brand" / "brand-mark-dark.svg").read_text(encoding="utf-8")
    mark = Image.open(BytesIO(svg_to_bytes(svg_string=svg, width=20, height=20))).convert("RGBA")
    for y in range(mark.height):
        for x in range(mark.width):
            _, _, blue, alpha = mark.getpixel((x, y))
            if alpha >= 108:
                draw.point((76 + x, 35 + y), CREAM if blue > 200 else GOLD)


def frames():
    scene = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(scene)
    landscape(draw)
    facade(draw)
    foliage(draw)
    sign(draw)
    # At 10 fps the three bays settle in sequence, ending with the sign.
    for tick in range(45):
        frame = scene.copy()
        draw = ImageDraw.Draw(frame)
        market(draw, min(tick, 11))
        office(draw, tick - 12)
        download(draw, tick - 26)
        if 38 <= tick <= 43:
            x = (75, 80, 86, 92, 96, 98)[tick - 38]
            draw.line((x - 3, 34, x + 2, 34), CREAM)
            draw.line((x, 33, x, 35), CREAM)
        yield frame.resize((960, 264), Image.Resampling.NEAREST)


def main():
    animation = list(frames())
    # One exact palette for the entire sequence keeps unchanged pixels stable.
    palette = sorted({color for frame in animation for _, color in frame.getcolors(256)})
    if len(palette) > 256:
        raise ValueError("The studio palette exceeds the GIF color limit")
    indexed = Image.new("P", (1, 1))
    indexed.putpalette([channel for rgb in palette for channel in rgb])
    images = [frame.quantize(palette=indexed, dither=Image.Dither.NONE) for frame in animation]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    images[-1].save(OUTPUT / "studio-still.png", optimize=True)
    # Omitting loop= makes this a single play. Pillow merges identical holds.
    images[0].save(OUTPUT / "studio.gif", save_all=True, append_images=images[1:],
                   duration=100, disposal=1, optimize=False)


if __name__ == "__main__":
    main()
