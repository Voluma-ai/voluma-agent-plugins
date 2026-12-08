"""Floor finish colours, shared by the IFC builder, the report images and the PDF report, so Voluma and the report match."""
FINISH_COLOURS = [("tile", "#cfd4d6"), ("mahogany", "#8e3b2c"), ("oak", "#c9a978"), ("laminate", "#d2b48c"), ("timber", "#9a8f80"),
                  ("chipboard", "#b8a07a"), ("concrete", "#a9a9a9"), ("vinyl", "#a7b8a0"), ("carpet", "#8a8fa8"), ("plank", "#b08a5a")]
UNKNOWN_FINISH_COLOUR = "#e2ddd3"


def finish_colour(name):
    """Colour for a floor finish name: the first table entry whose key occurs in the name, else a neutral beige."""
    n = (name or "").lower()
    for k, c in FINISH_COLOURS:
        if k in n: return c
    return UNKNOWN_FINISH_COLOUR
