ORANGE = "#FF8D42"
GOLD = "#FFD078"
CREAM = "#FFF2D5"
DARK = "#171719"

POLYGONS = (
    (
        ORANGE,
        ((0, 0), (55, 45), (110, 0),
         (110, 100), (55, 156), (0, 100))
    ),
    (
        GOLD,
        ((0, 0), (55, 45), (14, 64))
    ),
    (
        GOLD,
        ((110, 0), (55, 45), (96, 64))
    ),
    (
        CREAM,
        ((0, 100), (55, 75), (110, 100),
         (55, 156))
    ),
    (
        DARK,
        ((18, 70), (41, 81), (23, 89))
    ),
    (
        DARK,
        ((92, 70), (69, 81), (87, 89))
    ),
    (
        DARK,
        ((43, 115), (67, 115), (55, 129))
    )
)


def inside_polygon(x, y, points):

    inside = False
    previous = len(points) - 1

    for index in range(len(points)):

        x1, y1 = points[index]
        x2, y2 = points[previous]

        if (y1 > y) != (y2 > y):

            intersection = (
                (x2 - x1) * (y - y1)
                / (y2 - y1) + x1
            )

            if x < intersection:
                inside = not inside

        previous = index

    return inside


def sample_pixel(x, y):

    for color, points in reversed(POLYGONS):

        if inside_polygon(x, y, points):
            return color

    return None


def ansi_color(color, background=False):

    red = int(color[1:3], 16)
    green = int(color[3:5], 16)
    blue = int(color[5:7], 16)

    mode = 48 if background else 38

    return f"\033[{mode};2;{red};{green};{blue}m"


def render_cell(top, bottom):

    reset = "\033[0m"

    if top is None and bottom is None:
        return " "

    if top is not None and bottom is None:

        return ansi_color(top) + "\u2580" + reset

    if top is None and bottom is not None:

        return ansi_color(bottom) + "\u2584" + reset

    return (
        ansi_color(top)
        + ansi_color(bottom, background=True)
        + "\u2580"
        + reset
    )


def render_fox(columns=24):

    if not 10 <= columns <= 40:
        raise ValueError("Fox width must be 10-40 columns")

    height = round(columns * 156 / 110 * 0.84)

    if height % 2:
        height += 1

    pixels = []

    for y in range(height):

        row = []

        for x in range(columns):

            sample_x = (x + 0.5) * 110 / columns
            sample_y = (y + 0.5) * 156 / height

            row.append(
                sample_pixel(sample_x, sample_y)
            )

        pixels.append(row)

    lines = []

    for y in range(0, height, 2):

        line = ""

        for x in range(columns):

            line += render_cell(
                pixels[y][x],
                pixels[y + 1][x]
            )

        lines.append(line)

    return lines
