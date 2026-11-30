# Our Family Tree (interactive)

A local website that turns everything in the **Family Tree** folder (Mom's binder,
the photos, and *Nieuwenhuis Family Tree.docx*) into a zoomable family tree with a
page for every family.

## Run it

```bash
cd "Family Tree/family-tree-app"
./start.sh                 # or:  python3 server.py --open
```

Then open <http://localhost:8000>. Press **Ctrl+C** to stop.

- `python3 server.py --port 8080` uses a different port.
- `python3 server.py --lan` lets phones, tablets and other computers on the same Wi-Fi
  open it (the server prints the address to use).

The server only needs plain Python 3, nothing else.

## Share it

The finished website is just the files in `public/`. Opening `Family Tree Program.html` by double-click
works too, with no server needed, because the data is also written as `data/family.js`.

- **As one file:** `../.venv/bin/python build.py --zip` writes
  `Family Tree/2026 Family Tree v.1.zip` (about 150 MB). The site files sit at the top of the zip
  with a "HOW TO OPEN.txt" note, so unzipping gives one folder with
  Family Tree Program.html inside. If someone opens it without unzipping, the page explains how to unzip it. For a
  new version, give it a name: `../.venv/bin/python build.py --zip "2026 Family Tree v.2"`.
  Recipients unzip it and double-click `Family Tree Program.html`. It's too big for email, so share it
  through Google Drive, Dropbox or OneDrive. Make the zip again after every update.
- **As a website:** upload the *contents* of `public/` to any static web host (for example
  Netlify, Cloudflare Pages or GitHub Pages). People then just open a link, and you
  re-upload after each update.

## What's in it

- **Tree**: every family from the binder, oldest at the top in the largest type, with
  names getting smaller each generation. Scroll or pinch to zoom, drag to pan, or use the
  + / − / ⤢ / ⌂ buttons. Click a family to open its page. Every child has a box of their
  own under their parents, in the order of the family sheet: a family box if they have a
  family page (with their spouse in it), otherwise a smaller person box. Click a person box
  to jump to that child on their parents' page. On the big tree, small branches (a family
  with at most two generations below it) hang under their family as an indented column so
  the tree doesn't get too wide; the tree on a family page always spreads out (`compact` in
  `public/js/app.js` and `public/js/tree.js`). A dashed line marks the second parent's line where two
  lineages join (Walter McIntyre + Florence Nieuwenhuis, George McIntyre + Nellie
  Nieuwenhuis, Colonel Leroy McIntyre + Grace Worth).
- **Family pages**: a tree with that family at the top and all their descendants, the
  husband's and wife's details, their children (linked to their own families), photos,
  stories and documents that mention them, the original binder pages, and the full
  transcription.
- **Families**: every family, grouped by generation, with a filter box.
- **Stories**: memories, letters and life stories (Grandma McIntyre's Memories, Nellie
  McIntyre Story, "Old Nieuwenhuis Life", the 1945 convention letter), each a collapsible card.
  Below them are the typed family histories (c. 1987), the family register and the photo pages.
  On family pages, those are in **Transcriptions**: one entry per family history (all its pages
  combined), one register entry per family (its pages in K order) and one per photo page, each
  with a label for its kind. A story that runs over several pages is one story.
- **Search** (top right) finds any husband, wife, child or family.
- **Night mode:** the moon/sun button in the top bar switches between day and night colors.
  Until someone presses it, the site follows their device's light/dark setting. All colors are
  named settings at the top of `public/css/style.css` (day values, then night values). They
  include the branch colors (`--br-…`), the lines between families (`--edge`) and the dashed
  second-parent line (`--edge-2`, teal).
- **Two lines joined:** when a husband and wife both come from families in the tree and from
  different lines (George McIntyre & Nellie Nieuwenhuis, Walter McIntyre & Florence
  Nieuwenhuis), their card's color bar is half each color: the husband's line on the left and
  the wife's on the right, meeting at a 45° angle. This is worked out by `family_lines()` in
  `build.py`.
- The photo viewer has rotate buttons (⟲ ⟳) because some binder pages were photographed
  sideways. Your browser remembers the rotation you choose.
- Every section of a family page (tree, couple, children, photos, documents, stories,
  binder pages, transcriptions, updates) opens and closes by clicking its heading. A section
  only appears when it has something in it. **Expand all** /
  **Collapse all** are in the bar under the family's name. Documents, Transcriptions and
  Most recent update start closed, and the rest start open (`SECTIONS_CLOSED_BY_DEFAULT` in
  `public/js/app.js`). After that, your browser remembers what you opened or closed, for
  every family page.
- **Most recent update**: the last block on every family page shows that family's newest
  update (see *Recording updates* below).
- **Add Update** (top right) opens `update.html` in a new tab. It's a form for new or
  corrected information and photos, under a banner reading "Everything you send may be
  shared publicly". Its numbered sections open one at a time as the sender reaches them
  (**Continue**), and any heading can be clicked to jump. Every question is optional except
  the single **Public Sharing Acknowledgement** box in section 8. Opened from a family
  page, the form has that family already chosen. **Send** doesn't open anything. It shows the
  finished message with two buttons, **Open in Gmail** (a new email to harmonkyled@gmail.com,
  subject "Family Tree Update Request", already filled in) and **Copy message**. The message
  leaves out the acknowledgement. It starts with a short "How to apply this update" block, then
  lists each detail on its own labelled line. You can paste a received update straight into an
  AI assistant working on this folder and it can apply it as written. Before pasting, save any
  attached photos in `Family Tree/Added`. Nothing is uploaded or stored by the site. The address
  and subject are at the top of `public/js/update.js`.

## Rebuilding after you change the source files

If you add or edit folders, `.txt` transcriptions or photos in *Moms binder*, or update the
Word document, rebuild the data:

```bash
cd "Family Tree/family-tree-app"
../.venv/bin/python build.py          # only converts new images
../.venv/bin/python build.py --force  # re-convert every image
```

The build needs `pillow`, `pillow-heif` and `python-docx`, which are installed in the
`Family Tree/.venv` virtual environment. To recreate it:
`uv venv ../.venv && uv pip install --python ../.venv/bin/python pillow pillow-heif python-docx`.

How the build works:

- Each folder in *Moms binder* that contains a `.txt` with the same name is one family.
  The HUSBAND / WIFE / CHILDREN sections of the transcription are parsed. `Photo N.jpg`
  files become photos, and `.HEIC` files become "binder pages".
- Families are linked automatically: a husband or wife is matched to the child entry in
  the family they were born into (first name, surname, birth year, and the listed
  father/mother all have to agree).
- Families that appear in two folders (Walter & Florence, George & Nellie,
  Klaas & Grace) are merged.
- Stories that aren't inside a family folder, and the sections of the Word document, are
  assigned to families by the tables near the top of `build.py` (`LOOSE_STORIES`,
  `KLAAS_CHILDREN`, `DOCX_PHOTO_PAGES`). Edit those tables to change where a story shows up.
- `ROTATE` in `build.py` turns specific scans upright for everyone (for example
  `"IMG_0123": 90`).
- `photo_crops.py` cuts individual photos out of photo pages, the newspaper clipping and
  the military pages, keeping the caption printed with each one. Each entry says who is in
  the photo. Every photo, cut-out or `Photo N.jpg`, is shown on each family page where
  someone in it appears: the family they grew up in, and the family they started.

## Recording updates

To add a new family, make a folder named like the others (`Kyle & Kristal Harmon`) under
its line in *Moms binder*. Put a `.txt` with the same name in it, in the same format as the
binder sheets, and add photos named `Kyle & Kristal Harmon Photo 1.jpg`, and so on. On the
parents' sheet, add the marriage to that child's line
(`— 2 July 2012, Santa Barbara, California — Kristal Alegra Hutchins`) so the two
families link.

At the end of any sheet you can add:

```
PHOTOS
- Photo 1 — Kyle, Mason and Kristal Harmon in Poznań, Poland (2026)

UPDATES (newest first)
- 24 November 2026
  Updated: Kyle Dalaine Harmon — marriage date, marriage place, spouse
  Added: Kyle & Kristal Harmon family — Kyle's own family page
```

`PHOTOS` gives the photo files captions. To **tag the people in a photo**, add an indented
`People:` line under it with their names, separated by commas:

```
PHOTOS
- Photo 1 — Leland & Leasa Harmon with Kenneth, Kyle, Caleb and Britta
  People: Leland Dewey Harmon, Leasa Kay Harmon, Kenneth Lee Harmon, Kyle Dalaine Harmon
```

A tagged photo is also shown on the page of every family a tagged person grew up in or
started, under the photo it says "In this photo:" with a link to each person, and in the
Children table each child shows the photos they are tagged in. Names are matched to people
in the tree: first and last name are enough (a wife can be named by her maiden or married
surname), and a middle name or initial picks between two people with the same name. People
in or next to the photo's own family are preferred. The build prints a `! photo tags` line
for any name it can't place. The Add Update form has a "Tag the people in it" box for each
photo, which goes into the email as the same `People:` line. Photos cut out of pages
(`photo_crops.py`) are tagged from their `people` entries, and by name with `tagged`.

**Photo numbers:** every photo has a small permanent number under it ("Photo 34"), so people
can ask for a tag with "Tag Kyle Harmon in Photo 34" (the Add Update form has a "Tag people in
photos already on the site" part for this). The numbers are kept in `photo_numbers.json`,
which also says where each photo comes from (its file, or the page it was cut from in
`photo_crops.py`) and who is tagged in it. A number never changes or gets reused; new photos
get the next one. Commit `photo_numbers.json` with the site so the numbers stay the same.

**Replacing a photo:** save the new picture under the same file name and rebuild. The build
converts it again, and every photo's web address carries a version code, so browsers show the
new picture straight away.

**Documents** (marriage certificates, affidavits, articles, letters): put the file in the
family's folder named `<Family> Document 1.jpg` (also `.png`, `.heic` or `.pdf`), or put any
files in a `Documents` folder inside it. Name each one in a `DOCUMENTS` section of the sheet:

```
DOCUMENTS
- Document 1 — Marriage certificate, Santa Barbara, California, 2 July 2012
```

A PDF opens in a new tab, with a picture of its first page as the thumbnail. A `.txt` with the
same name as a document (for example `Documents/Donald McIntyre Deputy Letter.txt`) is shown
as its transcription.

**Stories:** any other `.txt` in a family's folder is a story. Its first line is the title, the
lines up to the first blank line say where it came from, and the rest is the story. Pictures of
its pages named `<story name> Pg1.jpg`, `Pg2`, … appear with the text in Transcriptions, and
the story itself appears under Stories (see `Nellie McIntyre Story.txt` in George & Nellie
McIntyre).

A photo's title in `photo_crops.py` can have a `subcaption` second line. The source pictures
for the "4 Pictures" photos are in `Family Tree/Added/Misc Added`, so keep that folder. Pages already in
the binder or the Word document that are documents are listed in `DOCUMENT_PAGES` and
`DOCUMENT_STORIES` in `build.py`. Each one is shown, with its transcription, on the pages of
the families it names. Each `UPDATES` entry is a date followed by
indented lines, each starting with **Added**, **Updated**, **Corrected** or **Removed**,
then *who or what — which fields or parts*. List only what changed, not the new
information itself (that belongs in the sheet above). The newest entry is shown in the
"Most recent update" block, and older entries fold away underneath it. Rebuild afterwards.

## Files

```
family-tree-app/
  build.py          reads the source folders → public/data/family.json + public/media/
  server.py         small local web server
  start.sh          build if needed, then serve and open the browser
  public/
    Family Tree Program.html (the tree), css/style.css, js/tree.js (layout + zoom), js/app.js (pages, search, viewer)
    update.html, css/update.css, js/update.js   ("Add Update" form → email)
    data/family.json
    media/full/*.jpg, media/thumb/*.jpg   (browser-friendly copies of every photo and scan)
```

The original files are only read, never modified.
