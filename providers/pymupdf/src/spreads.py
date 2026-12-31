"""Cut the double pages of a PDF into single pages: a book scanned two pages at a time, or a printout with two pages
on each sheet.

Each half becomes a page of its own, in reading order. Nothing is drawn again: both halves show the page they came
from through a frame of their own, so pictures are stored once and stay as sharp as they were. Text that can be
selected is divided between the two, so that a search or a copy on one page does not find the words of the other.
"""
import os
import re
import shutil

import fitz
from PIL import Image, ImageChops, ImageFilter, ImageStat

DOTS = 2            # dots per point when a page is drawn to look for its fold
INK = 40            # a dot this much darker than the paper around it is ink (of 255)
SHADE = 0.75        # paper in a shadow is at least this bright, compared with the rest of the paper
NEAR = 12           # ink counts when a square this many dots to each side of it ...
ENOUGH = 20         # ... holds this many dots of ink. A letter does, and a speck of dust does not
MOST = 0.8          # a page is a scan when pictures cover this much of it
REACH = 0.15        # the fold is looked for this far to each side of the middle, as a share of the width
EDGE = 0.9          # a row with this share of ink across the middle of the sheet is not part of a page
LINE = 0.7          # ink is the fold itself when it fills this share of the height of the page ...
THIN = 0.05         # ... between two empty stretches, and is no wider than this share of the width
ASIDE = 0.01        # where only one page has anything on it, the cut stays this share of the width away from it
LARGEST = 16_000_000    # dots in the drawing of one page; a poster is drawn with fewer dots per point
PLACES = {"XYZ": (0, 1), "FitR": (0, 3), "FitH": (None, 0), "FitBH": (None, 0), "FitV": (0, None), "FitBV": (0, None)}


def chosen(spec, total):
    """The chosen pages, counted from 0, in the words the other PDF utilities understand."""
    text = re.sub("[\u2010-\u2015]", "-", str(spec or "").strip().lower())     # phones and word processors change the dash
    picked = set()
    for part in (part.strip() for part in text.split(",")):
        if part in ("odd", "even"):
            picked.update(range(part == "even", total, 2))
            continue
        found = re.fullmatch(r"(\d+|l)?(?:\s*(-)\s*(\d+|l)?)?", part)
        if not found or not (found[1] or found[3]):
            raise ValueError(f"cannot read the page selection {part!r}. Write pages and ranges with commas, such as 1,3-5. "
                             "4- means page 4 to the end, l means the last page, and odd or even work too")
        first, last = (total if end == "l" else int(end) if end else None for end in found.group(1, 3))
        low = 1 if first is None else first
        high = (total if last is None else last) if found[2] else low
        if not 1 <= low <= high <= total:
            raise ValueError(f"page selection {part!r} is out of range: this PDF has {total} page{'s' * (total != 1)}")
        picked.update(range(low - 1, high))
    return sorted(picked)


def _is_scan(page):
    """Whether the page is a picture of a page: images cover nearly all of it."""
    turn = _turn(page)                  # a picture is told as it lies in the file, and a scanner often stores a page turned
    covered = sum(((fitz.Rect(image["bbox"]) * turn).normalize() & page.rect).get_area() for image in page.get_image_info())
    return covered >= MOST * page.rect.get_area()


def _fold(page):
    """Where the two pages of a scanned double page meet, in points from its left edge, or None if that does not show.

    Between the two pages there is a band with nothing on it, and often the fold itself: a dark line from top to
    bottom. Paper is rarely even and never clean, so ink is judged against the paper around it.
    """
    shown = page.rect
    dots = min(DOTS, (LARGEST / max(shown.get_area(), 1)) ** 0.5)
    band = fitz.Rect(shown.width * (0.5 - REACH), 0, shown.width * (0.5 + REACH), shown.height)
    pix = page.get_pixmap(matrix=fitz.Matrix(dots, dots), clip=band, colorspace=fitz.csRGB, alpha=False)
    red, green, blue = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).split()
    gray = ImageChops.darker(ImageChops.darker(red, green), blue)       # coloured ink is dark in one of the three
    wide, high = gray.size
    paper = gray.copy()
    paper.thumbnail((600, 600))
    paper = paper.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(3))
    least = int(ImageStat.Stat(paper).median[0] * SHADE)
    paper = paper.point(lambda value: max(value, least)).resize(gray.size, Image.Resampling.BILINEAR)
    ink = ImageChops.subtract(paper, gray).point(lambda value: 255 if value >= INK else 0)
    # A row that is dark from side to side is the glass of the scanner or a picture over both pages, and says nothing.
    rows = ink.resize((1, high), Image.Resampling.BOX).point(lambda value: 255 if value >= EDGE * 255 else 0)
    rows = rows.filter(ImageFilter.MaxFilter(2 * (high // 100) + 1)).resize(ink.size, Image.Resampling.NEAREST)
    ink = ImageChops.subtract(ink, rows)
    window = (2 * NEAR + 1) ** 2
    crowded = ink.filter(ImageFilter.BoxBlur(NEAR)).point(lambda value: 255 if value * window >= ENOUGH * 255 else 0)
    marks = ImageChops.darker(ink, crowded)
    busy = marks.getprojection()[0]
    spans, at = [], 0                   # stretches of columns with ink in them and without, in turn
    while at < wide:
        end = at
        while end < wide and busy[end] == busy[at]:
            end += 1
        spans.append([at, end, bool(busy[at])])
        at = end
    folds = []
    for place in range(1, len(spans) - 1):
        start, end, inked = spans[place]
        # Ink in a thin stretch between two empty ones is the fold itself if it runs down the page without a break.
        # A column of words or numbers has the space between its rows.
        if inked and end - start <= THIN * shown.width * dots:
            if sum(marks.crop((start, 0, end, high)).getprojection()[1]) >= LINE * high:
                folds.append((start, end))
                spans[place][2] = False
    runs = []
    for start, end, inked in spans:
        if not inked and runs and runs[-1][1] == start:
            runs[-1][1] = end
        elif not inked:
            runs.append([start, end])
    if not runs:
        return None
    middle = wide / 2
    across = [run for run in runs if run[0] <= middle <= run[1]]
    start, end = across[0] if across else max(runs, key=lambda run: (run[1] - run[0], -abs(run[0] + run[1] - wide)))
    folds = [fold for fold in folds if start <= fold[0] and fold[1] <= end]
    if folds:
        cut = sum(min(folds, key=lambda fold: abs(fold[0] + fold[1] - wide))) / 2
    elif start > 0 and end < wide:
        cut = (start + end) / 2
    elif across:
        return None                     # one of the two pages is empty here, so the band does not say where they meet
    else:
        aside = min(ASIDE * shown.width * dots, (end - start) / 2)
        cut = end - aside if end < middle else start + aside
    return band.x0 + cut / dots


def _refs(doc, xref, key):
    """The objects an array names, or None if it holds something other than names of objects."""
    kind, value = doc.xref_get_key(xref, key)
    if kind == "null":
        return []
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]), compressed=True)
    if not value.startswith("[") or re.sub(r"\d+ 0 R|[\[\]\s]", "", value):
        return None
    return [int(number) for number in re.findall(r"(\d+) 0 R", value)]


def _turn(page, back=False):
    """From the page as it lies in the file to the page as it is shown, or back. The file keeps a page unturned, and
    the two ways of turning it count in the unit of the page, which is not always a point."""
    unit = (page.rect.get_area() / page.cropbox.get_area()) ** 0.5
    turn = page.derotation_matrix if back else page.rotation_matrix
    return fitz.Matrix(1 / unit, 1 / unit) * turn * fitz.Matrix(unit, unit)


def _beside(page, cut):
    """What lies on the page besides its drawing: the links, notes and form fields right of the cut, and how far the
    letters that stand on the cut reach to each side of it."""
    # A link is told as it is shown, a note and a field as the library turns them back, a letter as it lies in the file.
    boxes = {link["xref"]: fitz.Rect(link["from"]) for link in page.get_links()}
    for note in page.annots():
        boxes[note.xref] = (note.rect * page.rotation_matrix).normalize()
        if note.popup_xref:
            boxes[note.popup_xref] = boxes[note.xref]
    boxes.update((field.xref, (field.rect * page.rotation_matrix).normalize()) for field in page.widgets())
    turn = _turn(page)
    right = {xref for xref, box in boxes.items() if (box.x0 + box.x1) / 2 > cut}
    over = [cut, cut]
    for block in page.get_text("rawdict", flags=0)["blocks"]:
        for row in block.get("lines", ()):
            for span in row["spans"]:
                for letter in span["chars"]:
                    box = (fitz.Rect(letter["bbox"]) * turn).normalize()
                    if box.x0 < cut < box.x1:
                        over = [min(over[0], box.x0), max(over[1], box.x1)]
    return right, over


def _show(page, part, hidden):
    """Make the page show only this part of what it shows now, and take the words out of the part it is to hide.

    The frame is stored as the page lies in the file: not turned, in its own unit, and counted from the left edge of
    the sheet and down from its top edge.
    """
    doc, xref, back = page.parent, page.xref, _turn(page, back=True)
    hidden = (hidden * back).normalize()
    if page.get_text(clip=hidden).strip():
        page.add_redact_annot(hidden)
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                              text=fitz.PDF_REDACT_TEXT_REMOVE)
    flat = (part * back).normalize()
    unit = (page.rect.get_area() / page.cropbox.get_area()) ** 0.5
    start, sheet = page.cropbox_position, page.mediabox
    page.set_cropbox(fitz.Rect(flat.x0 / unit + start.x, flat.y0 / unit + start.y, flat.x1 / unit + start.x,
                               flat.y1 / unit + start.y) & fitz.Rect(sheet.x0, 0, sheet.x1, sheet.height))
    frame = doc.xref_get_key(xref, "CropBox")[1]
    doc.xref_set_key(xref, "MediaBox", frame)       # for the programs that read the size of a page from its sheet
    for box in ("TrimBox", "BleedBox", "ArtBox"):   # they described the double page
        doc.xref_set_key(xref, box, "null")
    across, upright = (sorted(map(float, frame.strip("[]").split()[first::2])) for first in (0, 1))
    return across[0], upright[0], across[1], upright[1]


def _halve(doc, number, cut, left_first):
    """Put the second half of a double page after it as a page of its own. Returns the object of each half and where
    the second one lies on the sheet."""
    page = doc[number]
    wide, high = page.rect.width, page.rect.height
    right, over = _beside(page, cut)
    first = page.xref
    notes, written = _refs(doc, first, "Annots"), doc.xref_get_key(first, "Annots")[1]
    del page
    # Taking words out of a page takes the links over them along, so the links wait outside until that is done.
    doc.xref_set_key(first, "Annots", "null")
    doc.fullcopy_page(number, number + 1 if number + 1 < len(doc) else -1)
    second = doc[number + 1].xref
    later = left_first                      # whether the second half is the right one
    # A letter on the cut shows on both pages, so it stays in both.
    halves = {False: (fitz.Rect(0, 0, cut, high), fitz.Rect(over[1] + 0.1, 0, wide, high)),
              True: (fitz.Rect(cut, 0, wide, high), fitz.Rect(0, 0, over[0] - 0.1, high))}
    frames = [_show(doc[number + place], *halves[later == bool(place)]) for place in (0, 1)]
    for xref, home in ((first, not later), (second, later)):
        if notes is None:                   # they cannot be told apart, so they stay where they were
            mine = written if xref == first else "null"
        else:
            kept = [note for note in notes if (note in right) == home]
            mine = "[" + " ".join(f"{note} 0 R" for note in kept) + "]" if kept else "null"
            for note in kept if xref == second else ():
                if doc.xref_get_key(note, "P")[0] != "null":        # a note that names its page
                    doc.xref_set_key(note, "P", f"{second} 0 R")
        doc.xref_set_key(xref, "Annots", mine)
    return first, second, frames[1]


def _aim(doc, halves):
    """Point what leads into the second half of a double page at the page it has become: bookmarks, links and named
    places. Wherever a place in the file is written down, it is a page and a corner on it."""
    place = re.compile(r"\[\s*(\d+) 0 R\s*/(%s)\b([^\[\]<>()/]*)\]" % "|".join(PLACES))

    def moved(found):
        if int(found[1]) not in halves:
            return found[0]
        second, (left, bottom, right, top) = halves[int(found[1])]
        numbers = found[3].split()
        try:
            x, y = (None if at is None or numbers[at] == "null" else float(numbers[at]) for at in PLACES[found[2]])
        except (IndexError, ValueError):
            return found[0]
        # The corner named is the top left one of what the reader then shows.
        if (x, y) == (None, None) or not (x is None or left <= x + 0.01 < right) or not (y is None or bottom < y - 0.01 <= top):
            return found[0]
        return found[0].replace(f"{found[1]} 0 R", f"{second} 0 R", 1)

    for xref in range(1, doc.xref_length()):
        if doc.xref_is_stream(xref):
            continue
        written = doc.xref_object(xref, compressed=True)
        if "/Fit" in written or "/XYZ" in written:
            aimed = place.sub(moved, written)
            if aimed != written:
                doc.update_object(xref, aimed)


def _settings(s):
    """Where to cut, whether to look for the fold first, whether the right half comes first, and whether a cover stays whole."""
    percent = s.get("split_percent", 50)
    if type(percent) not in (int, float) or not 1 <= percent <= 99:
        raise ValueError("split_percent must be between 1 and 99")
    for name in ("find_fold", "right_to_left", "keep_cover"):
        if type(s.get(name, False)) is not bool:
            raise ValueError(f"{name} must be true or false")
    return percent, s.get("find_fold", False), s.get("right_to_left", False), s.get("keep_cover", False)


def write(inp, s, out_dir):
    percent, look, right_first, cover = _settings(s)
    out = os.path.join(out_dir, "pages.pdf")
    with fitz.open(inp) as doc:
        if not doc.is_pdf:
            raise ValueError("this file is not a PDF")
        if doc.needs_pass:
            raise ValueError("this PDF is password-protected; run document.pdf.decrypt on it first")
        if doc.get_ocgs():
            raise ValueError("this PDF has layers. Export a flat copy to preserve layer visibility")
        named = str(s.get("pages", "") or "").strip().lower()
        if named == "wide":
            numbers = [number for number in range(len(doc)) if doc[number].rect.width > doc[number].rect.height]
        else:
            numbers = chosen(named, len(doc)) if named else list(range(len(doc)))
        alone = cover and numbers == [0]
        if cover:
            numbers = [number for number in numbers if number]
        signed = doc.get_sigflags() == 3
        folds = {number: _fold(doc[number]) for number in numbers if look and _is_scan(doc[number])}
        unseen = [number + 1 for number in folds if folds[number] is None]
        halves = {}
        for number in reversed(numbers):
            wide = doc[number].rect.width
            cut = folds.get(number) or wide * percent / 100
            first, second, frame = _halve(doc, number, cut, not right_first)
            halves[first] = (second, frame)
        if halves:
            _aim(doc, halves)
            doc.save(out, garbage=1, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP, no_new_id=True)
        pages = len(doc)
    warnings = []
    if not numbers:
        # Nothing changed, so the file goes back as it came: writing it again would undo a signature all the same.
        shutil.copyfile(inp, out)
        if alone:
            warnings.append("Nothing was cut: the only page to cut is the cover, and keep_cover leaves it whole.")
        else:
            warnings.append("Nothing was cut: no page is wider than it is tall. If the pages hold two pages each all "
                            "the same, leave pages blank to cut every page.")
    if unseen:
        many = len(unseen) > 1
        listed = ", ".join(map(str, unseen[:20])) + (" and others" if len(unseen) > 20 else "")
        where = "in the middle" if percent == 50 else f"at {percent:g}% of the width"
        warnings.append(f"No fold shows on page{'s' * many} {listed}: {'they were' if many else 'it was'} cut {where}.")
    if signed and numbers:
        warnings.append("This PDF was signed. The signature no longer holds, because the pages have changed.")
    props = {"format": "pdf", "pages": pages, "spreads": len(numbers), "folds_found": len(folds) - len(unseen),
             "bytes": os.path.getsize(out)}
    if warnings:
        props["warnings"] = warnings
    return {"document": {"path": out, "format": "pdf", "props": props}}
