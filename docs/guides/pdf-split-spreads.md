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
| `cut` | `fold` | `fold` looks on a scan for the place where the two pages meet. `middle` cuts every page exactly in half. |
| `order` | `left-first` | Which half comes first. Use `right-first` for a book read from right to left, such as Arabic, Hebrew or manga. |
| `pages` | every wide page | The pages to cut, such as `2-` for page 2 to the end, `3-10`, `l` for the last page, `odd` or `even`. Pages left out stay whole. |

## Where a page is cut

A book rarely lies exactly in the middle of the glass, so half of a scan is not
one page of the book. With `cut` at `fold`, a scanned page is cut where its two
pages meet: at the fold when it shows as a dark line from top to bottom, and
otherwise in the middle of the empty band between the two blocks of text. Dust,
uneven paper, a shadow in the fold and the dark glass above and below the book
do not mislead it. The fold is looked for near the middle of the page only.

Sometimes nothing shows where the pages meet: one of the two is empty, or a
picture runs over both. Such a page is cut in the middle, and the run names it,
so you can check those pages.

A page that was typeset, not scanned, is always cut exactly in the middle,
because that is where its two pages were put together.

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
pages change, and the run says so.
