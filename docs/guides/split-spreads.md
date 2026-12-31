# Separate facing pages

A book laid open on a scanner gives a PDF with two book pages on every page. So
does a handout printed two pages to a sheet. Such a file is hard to read on a
phone, and the page numbers of the file do not match those of the book.

Run `bin/cw run document.pdf.split-spreads book.pdf --keep_cover true -o pages.pdf`.
Three spreads following the cover become six individual pages after it.
Choose `--right_to_left true` for a book read from the right. If the fold is
40% of the way across the visible sheet, use `--split_percent 40`.

On Windows, use `bin\cw.cmd` in place of `bin/cw`.

| Setting | Default | What it changes |
| --- | --- | --- |
| `split_percent` | `50` | Where to cut, as a percentage of the width from the visible left edge: `50` is the middle, `40` is left of it. |
| `right_to_left` | `false` | `true` puts the right half first, for a book read from right to left, such as Arabic, Hebrew or manga. |
| `keep_cover` | `false` | `true` leaves the first page whole. |
| `find_fold` | `false` | `true` looks on each scanned page for the place where its two pages meet, and cuts there. |
| `pages` | every page | The pages to cut, such as `2-` for page 2 to the end, `3-10`, `l` for the last page, `odd` or `even`. `wide` cuts only the pages that are wider than they are tall. Pages left out stay whole. |

The run reports how many `pages` the file has now, how many double pages
(`spreads`) it cut, and on how many of them it found the fold (`folds_found`).

## Finding the fold

A book rarely lies exactly in the middle of the glass, so half of a scan is not
one page of the book. With `--find_fold true` a scanned page is cut where its
two pages meet: at the fold when it shows as a dark line from top to bottom,
and otherwise in the middle of the empty band between the two blocks of text.

```sh
bin/cw run document.pdf.split-spreads book.pdf --find_fold true --pages wide -o pages.pdf
```

Dust, uneven paper, a shadow in the fold and the dark glass above and below the
book do not mislead it. The fold is looked for near the middle of the page only,
also on a scan that the scanner stored turned on its side.

Sometimes nothing shows where the pages meet: one of the two is empty, or a
picture runs over both. Such a page is cut at `split_percent`, and the run names
it, so you can check those pages. A page that was typeset, not scanned, is always
cut at `split_percent`, because that is where its two pages were put together.

The cut is one straight line from top to bottom. If the book lay crooked on the
glass, straighten the scan with `document.scan.cleanup` first.

## Single pages among the spreads

A scanned book often has single pages too: a cover scanned alone, or a plate.
`--pages wide` cuts only the pages that are wider than they are tall and leaves
the others whole. `--pages 2-` names the pages yourself.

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
shows its half of it, so the hidden half is still recoverable. Do not rely on
the cut to hide a page from someone. Use `document.pdf.redact` for confidential
information.

For a PDF with optional layers, export a flat copy first so hidden content stays hidden.
Password-protected PDFs are refused. Remove the password with
`document.pdf.decrypt` first. A signed PDF loses its signature, because its
pages change, and the run says so. A file in which nothing is cut comes back
byte for byte as it was, so its signature still holds.
