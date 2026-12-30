# Cut the double pages of a PDF into single pages

A book laid open on a scanner gives a PDF with two book pages on every page. So
does a handout printed two pages to a sheet. Such a file is hard to read on a
phone, and the page numbers of the file do not match those of the book. To cut
every double page of `book.pdf` in two, run

```sh
bin/cw run document.pdf.split-spreads book.pdf -o book-single.pdf
```

On Windows, use `bin\cw.cmd` in place of `bin/cw`.

Each half becomes a page of its own, the left one first. A page that is taller
than it is wide is left whole, so a cover scanned alone stays a single page. The
run reports how many `pages` the file has now, how many double pages
(`spreads`) it cut, and on how many of them it found the fold (`folds_found`).

| Setting | Default | What it changes |
| --- | --- | --- |
| `split_percent` | `0` | Where to cut, as a percentage of the width from the left edge of the page: `50` is the middle, `40` is left of it. `0` looks on a scan for the place where the two pages meet. |
| `right_to_left` | `false` | `true` puts the right half first, for a book read from right to left, such as Arabic, Hebrew or manga. |
| `keep_cover` | `false` | `true` leaves the first page whole, also when it is wider than it is tall. |
| `pages` | every wide page | The pages to cut, such as `2-` for page 2 to the end, `3-10`, `l` for the last page, `odd` or `even`. Pages left out stay whole. |

## Where a page is cut

A book rarely lies exactly in the middle of the glass, so half of a scan is not
one page of the book. Unless you say where to cut, a scanned page is cut where
its two pages meet: at the fold when it shows as a dark line from top to bottom,
and otherwise in the middle of the empty band between the two blocks of text.
Dust, uneven paper, a shadow in the fold and the dark glass above and below the
book do not mislead it. The fold is looked for near the middle of the page only,
also on a scan that the scanner stored turned on its side.

Sometimes nothing shows where the pages meet: one of the two is empty, or a
picture runs over both. Such a page is cut in the middle, and the run names it,
so you can check those pages.

A page that was typeset, not scanned, is always cut exactly in the middle,
because that is where its two pages were put together.

To set the place yourself, give it as a percentage of the width. This cuts
every double page 44% of the way across, and leaves a wide cover whole:

```sh
bin/cw run document.pdf.split-spreads book.pdf --split_percent 44 --keep_cover true -o book-single.pdf
```

The cut is one straight line from top to bottom. If the book lay crooked on the
glass, straighten the scan with `document.scan.cleanup` first.

To cut a file whose pages are upright and still hold two narrow pages each,
name the pages:

```sh
bin/cw run document.pdf.split-spreads leaflet.pdf --pages 1- -o leaflet-single.pdf
```

## What stays, and where it goes

Nothing is drawn again. Both halves show the page they came from, each through
a frame of its own, so a scan is as sharp as it was and is stored once: the
file hardly grows.

- Words that can be selected, such as the text of a typeset page or the text a
  scan got from OCR, are divided between the two pages. A search or a copy on
  one page does not find the words of the other.
- Links, comments, highlights and form fields go to the page they are on. One
  that lies across the cut goes to the page that holds most of it.
- Bookmarks and links that lead into the second half of a double page lead to the
  page it has become. Page labels start where they started before.

The whole picture of a scanned double page is still in the file, and each page
shows its half of it. Do not rely on the cut to hide a page from someone: take
the page out with `document.pdf.delete-pages` and they still hold the picture of
both. To remove something for good, use `document.pdf.redact`.

Password-protected PDFs are refused. Remove the password with
`document.pdf.decrypt` first. A signed PDF loses its signature, because its
pages change, and the run says so. A file in which nothing is cut comes back
byte for byte as it was, so its signature still holds.
