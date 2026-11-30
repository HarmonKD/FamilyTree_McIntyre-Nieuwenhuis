#!/usr/bin/env python3
"""
Build step for the interactive family tree.

Reads everything in the "Family Tree" folder (the family-group-sheet
transcriptions, photos, binder scans, the zip downloads and the Word document)
and produces:

    public/data/family.json   - every family, person, story and image
    public/media/...          - web-friendly JPEG copies (full size + thumbnails)

Run with the project virtualenv (it needs pillow, pillow-heif, python-docx):

    ../.venv/bin/python build.py            # incremental (skips existing images)
    ../.venv/bin/python build.py --force    # re-convert every image
    ../.venv/bin/python build.py --zip      # also make "2026 Family Tree v.1.zip" to share
    ../.venv/bin/python build.py --zip "2026 Family Tree v.2"   # …or give the zip another name
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:  # pragma: no cover
    sys.exit("pillow-heif is required:  uv pip install pillow pillow-heif python-docx")

import docx
from docx.oxml.ns import qn

from photo_crops import CROPS

APP_DIR = Path(__file__).resolve().parent
SOURCE_DIR = APP_DIR.parent                      # the "Family Tree" folder
BINDER_DIR = SOURCE_DIR / "Moms binder"
DOCX_PATH = SOURCE_DIR / "Nieuwenhuis Family Tree.docx"
DOCX_PAGES = "drive-download-"   # folder of the original photos of the Word document's pages
PUBLIC = APP_DIR / "public"
MEDIA = PUBLIC / "media"
DATA = PUBLIC / "data"
# Every photo's number ("Photo 34"), kept from build to build so a number never
# changes or gets reused. New photos get the next number. It also says where
# each numbered photo comes from, for applying "tag … in photo 34" requests.
PHOTO_NUMBERS = APP_DIR / "photo_numbers.json"

FULL_SIZE = 2000
THUMB_SIZE = 420

# Binder scans that were photographed sideways or upside down (content, not
# EXIF): degrees counter-clockwise to rotate so the page reads upright
# (90 = quarter-turn left, -90 = quarter-turn right, 180 = flip).
ROTATE = {
    "IMG_0122": 90,
    "IMG_0123": 90,
    "IMG_0124": 90,
    "IMG_0125": 90,
    "IMG_0129": 90,
    "IMG_0132": -90,
    "IMG_0137": -90,
    "IMG_0138": -90,
    "IMG_0139": -90,
    "IMG_0140": -90,
    "IMG_0141": -90,
    "IMG_0142": -90,
    "IMG_0143": -90,
    "IMG_0144": -90,
    "IMG_0148": -90,
    "IMG_0149": -90,
    "IMG_0155": -90,
    "IMG_0156": -90,
    "IMG_0159": 90,
    "IMG_0161": 90,
    "IMG_0165": 90,
    "IMG_0166": -90,
    "IMG_0167": 90,
    "IMG_0172": 90,
    "IMG_0173": 90,
    "IMG_0181": 90,
    "IMG_0186": 90,
    "IMG_0187": 90,
    "IMG_0191": 90,
    "IMG_0192": 90,
    "IMG_0194": 90,
    "IMG_0195": 90,
    "IMG_0197": 90,
    "IMG_0199": 90,
    "IMG_0200": 90,
    "IMG_0202": 90,
    "IMG_0204": 90,
    "IMG_0207": -90,
    "IMG_0209": 90,
    "IMG_0216": 90,
    "IMG_0217": 90,
    "IMG_0218": 90,
    "IMG_0219": 90,
    "IMG_0226": 90,
    "IMG_0228": 90,
    "IMG_0229": -90,
    "IMG_0233": 90,
    "IMG_0235": -90,
    "IMG_0236": -90,
    "IMG_0237": 90,
    "IMG_0239": 90,
    "IMG_0241": -90,
    "IMG_0243": -90,
    "IMG_0245": -90,
    "IMG_0247": -90,
    "IMG_0248": -90,
    "IMG_0249": -90,
    "IMG_0250": -90,
    "IMG_0251": -90,
    "IMG_0252": -90,
    "IMG_0253": -90,
    "IMG_0257": -90,
    "IMG_0258": -90,
    "IMG_0262": -90,
    "IMG_0263": -90,
    "IMG_0264": -90,
    "IMG_0268": 180,
    "IMG_0269": -90,
    "IMG_0270": -90,
    "IMG_0271": -90,
    "IMG_0272": -90,
    "IMG_0274": 90,
    "IMG_0275": -90,
    "IMG_0276": -90,
    "IMG_0297": 90,
    "4 Pictures": 90,          # Added/Misc Added — photographed sideways
}

# Existing pages and clippings that are documents (certificates, affidavits,
# articles). They are shown in the Documents section of the families named in
# "people" (same forms as photo_crops.py) instead of with the binder pages or
# stories, with the transcription from the family sheet or story.
DOCUMENT_PAGES = [
    {"page": "IMG_0127", "kind": "Marriage record",
     "title": "Applicant's affidavit for a marriage license — Colonel Leroy McIntyre and Grace Angel Worth, 24 October 1905",
     "people": ["colonel-leroy-and-grace-mcintyre"]},
    {"page": "IMG_0278", "kind": "Newspaper clipping",
     "title": "Human Statue of Liberty, Camp Dodge, World War I (John Nieuwenhuis is in the flame)",
     "people": ["john-and-belle-nieuwenhuis:husband"]},
]
DOCUMENT_STORIES = [
    {"story": "Changing Times", "kind": "Newspaper article",
     "title": "“Changing Times” — newspaper article about the Klaas Nieuwenhuis family (photo taken about 1925–26)",
     "people": ["klaas-and-grace-nieuwenhuis", "klaas-and-grace-nieuwenhuis:child:John, Fannie, William, Bertha, "
                "Dorothy, Margaret, Walter, Florence, Herman, Nellie, Evelyn, Burnell"]},
]
DOC_TYPES = (".jpg", ".jpeg", ".png", ".heic", ".pdf")

# Preferred left-to-right order for the oldest families on the big tree.
ROOT_ORDER = ["John & Lucy McIntire", "George & Flora Worth", "Daniel & Martha Van Gerpen"]

# ---------------------------------------------------------------------------
# Story sources that are not inside a family folder, and where they belong.
# ---------------------------------------------------------------------------
LOOSE_STORIES = [
    {
        "file": "Moms binder/Old Niewenhuis Life.txt",
        "title": "Klaas and Grace Nieuwenhuis — Old Nieuwenhuis Life",
        "source": "Binder page 118, submitted by Gwenda Jackson",
        "images": ["Moms binder/Old Niewenhuis Life.HEIC", "Moms binder/IMG_0297.HEIC"],
        "families": ["Klaas & Grace Nieuwenhuis"],
    },
    {
        "file": "Moms binder/Conventions - 1945.txt",
        "title": "1945 Convention at the John Nieuwenhuis Farm",
        "source": "Shared by Blanche Nelson (email, Nov 2012)",
        "images": ["Moms binder/IMG_0122.HEIC", "Moms binder/IMG_0123.HEIC"],
        "families": ["John & Belle Nieuwenhuis", "Harold & Blanche Nelson"],
    },
]

# Word document: which families each section heading belongs to.
KLAAS_CHILDREN = {
    "Klaas": "Klaas & Grace Nieuwenhuis",
    "John": "John & Belle Nieuwenhuis",
    "Fannie": "George & Fannie Oorlog",
    "William": "William & Frony Nieuwenhuis",
    "Bertha": "David & Bertha Brokofsky",
    "Dorothy": "Adolph & Dorothy Hieb",
    "Margaret": "Adolph & Margaret Hubner",
    "Walter": "Walter & Leona Nieuwenhuis",
    "Florence": "Walter & Florence McIntyre",
    "Herman": "Herman & Mary Nieuwenhuis",
    "Nellie": "George & Nellie McIntyre",
    "Evelyn": "Jesse & Evelyn Utterback",
    "Burnell": "Burnell & Nora Nieuwenhuis",
}
DOCX_PHOTO_PAGES = {
    "Changing Times": ["Klaas & Grace Nieuwenhuis"],
    "early Nieuwenhuis family": ["Klaas & Grace Nieuwenhuis"],
    "Oorlog / Hubner / Nieuwenhuis": ["George & Fannie Oorlog", "Adolph & Margaret Hubner", "Klaas & Grace Nieuwenhuis"],
    "(Van Gerpen)": ["William & Fenna Van Gerpen", "Klaas & Grace Nieuwenhuis", "George & Fannie Oorlog"],
    "cemetery headstones": ["Klaas & Grace Nieuwenhuis"],
    "Nieuwenhuis / Oorlog / Brokofsky": ["John & Belle Nieuwenhuis", "George & Fannie Oorlog", "William & Frony Nieuwenhuis",
                                         "David & Bertha Brokofsky", "Melvin & Pearl Brokofsky"],
    "Brokofsky / Hieb / Hubner / Nieuwenhuis": ["Melvin & Pearl Brokofsky", "Adolph & Dorothy Hieb",
                                                "Adolph & Margaret Hubner", "Walter & Leona Nieuwenhuis"],
    "McIntyre / Utterback / Nieuwenhuis": ["Walter & Florence McIntyre", "George & Nellie McIntyre",
                                           "Burnell & Nora Nieuwenhuis", "Jesse & Evelyn Utterback"],
    "Nieuwenhuis / McIntyre)": ["Klaas & Grace Nieuwenhuis", "George & Nellie McIntyre", "Donald & Evelyn McIntyre"],
    "group photos": ["Klaas & Grace Nieuwenhuis"],
    "Grandma McIntyre": ["George & Nellie McIntyre", "Leland & Leasa Harmon", "Donald & Evelyn McIntyre"],
}

SUFFIXES = {"jr", "sr", "ii", "iii"}
FACT_LABELS = {
    "Birth": "Born",
    "Marr.": "Married",
    "Marriage": "Married",
    "Death": "Died",
    "Burial": "Buried",
    "Occupation": "Occupation",
    "Occupation if other than housewife": "Occupation",
    "Places of residence": "Lived in",
    "His father": "Father",
    "Her father": "Father",
    "Mother's maiden name": "Mother",
    "Other wives": "Other marriages",
    "Other husbands": "Other marriages",
    "Military branch": "Military",
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def slugify(s: str) -> str:
    s = s.lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def name_tokens(name: str) -> list[str]:
    name = re.sub(r"\(.*?\)", " ", name or "")
    name = re.sub(r"\[.*?\]", " ", name)
    toks = [t for t in re.split(r"[\s,]+", name) if t]
    toks = [t for t in toks if norm(t) and norm(t) not in SUFFIXES]
    # Keep surname particles with the word after them ("Van Gerpen", not "Gerpen").
    merged: list[str] = []
    for t in toks:
        if merged and len(merged) >= 2 and norm(merged[-1]) in PARTICLES:
            merged[-1] = f"{merged[-1]} {t}"
        else:
            merged.append(t)
    return merged


PARTICLES = {"van", "von", "de", "der", "den", "ten", "ter", "vander", "vanden", "du", "la", "le"}


def first_name(name: str) -> str:
    t = name_tokens(name)
    return norm(t[0]) if t else ""


def last_name(name: str) -> str:
    t = name_tokens(name)
    return norm(t[-1]) if t else ""


def similar(a: str, b: str) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def year_of(text: str | None) -> int | None:
    if not text:
        return None
    m = re.search(r"\b(1[5-9]\d\d|20[0-4]\d)\b", text)
    return int(m.group(1)) if m else None


def years_in(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"\b(1[5-9]\d\d|20[0-4]\d)\b", text or "")]


# ---------------------------------------------------------------------------
# images
# ---------------------------------------------------------------------------
class MediaStore:
    def __init__(self, force: bool):
        self.force = force
        self.done: dict[str, dict] = {}
        (MEDIA / "full").mkdir(parents=True, exist_ok=True)
        (MEDIA / "thumb").mkdir(parents=True, exist_ok=True)
        self.count = 0

    def _key(self, ident: str) -> str:
        stem = slugify(Path(ident).stem)[:60]
        h = hashlib.sha1(ident.encode()).hexdigest()[:8]
        return f"{stem}-{h}"

    def add_bytes(self, ident: str, loader, caption: str = "", kind: str = "page", upright: bool = False,
                  source: Path | None = None) -> dict:
        """loader() -> PIL.Image. ident uniquely identifies the source.
        upright=True: the loader already returns the picture the right way up.
        source: the original file; when it is newer than the converted copy (a
        photo was replaced under the same name) it is converted again."""
        if ident in self.done:
            return dict(self.done[ident], caption=caption or self.done[ident]["caption"])
        key = self._key(ident)
        full = MEDIA / "full" / f"{key}.jpg"
        thumb = MEDIA / "thumb" / f"{key}.jpg"
        stale = bool(source and full.exists() and source.stat().st_mtime > full.stat().st_mtime)
        if self.force or stale or not full.exists() or not thumb.exists():
            im = loader()
            if not upright:
                im = ImageOps.exif_transpose(im)
                rot = ROTATE.get(Path(ident).stem)
                if rot:
                    im = im.rotate(rot, expand=True)
            im = im.convert("RGB")
            big = im.copy()
            big.thumbnail((FULL_SIZE, FULL_SIZE), Image.LANCZOS)
            big.save(full, "JPEG", quality=82, optimize=True, progressive=True)
            small = im.copy()
            small.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.LANCZOS)
            small.save(thumb, "JPEG", quality=78, optimize=True)
            self.count += 1
            if self.count % 20 == 0:
                print(f"  converted {self.count} images…", flush=True)
        with Image.open(thumb) as t:
            tw, th = t.size
        # "?v=" changes whenever the picture does, so browsers never show an old copy
        v = hashlib.sha1(thumb.read_bytes()).hexdigest()[:8]
        rec = {
            "src": f"media/full/{key}.jpg?v={v}",
            "thumb": f"media/thumb/{key}.jpg?v={v}",
            "caption": caption,
            "kind": kind,
            "ratio": round(tw / th, 3),
            "original": ident,
        }
        self.done[ident] = rec
        return dict(rec)

    def add_file(self, path: Path, caption: str = "", kind: str = "page") -> dict:
        ident = str(path.relative_to(SOURCE_DIR))
        return self.add_bytes(ident, lambda: Image.open(path), caption, kind, source=path)

    def add_pdf(self, path: Path, caption: str = "") -> dict:
        """A PDF document: copied as-is, with a picture of its first page as the thumbnail."""
        ident = str(path.relative_to(SOURCE_DIR))
        if ident in self.done:
            return dict(self.done[ident])
        key = self._key(ident)
        (MEDIA / "docs").mkdir(parents=True, exist_ok=True)
        dst = MEDIA / "docs" / f"{key}.pdf"
        thumb = MEDIA / "thumb" / f"{key}.jpg"
        if self.force or not dst.exists():
            shutil.copyfile(path, dst)
            self.count += 1
        if (self.force or not thumb.exists()) and shutil.which("pdftoppm"):
            tmp = MEDIA / "thumb" / f"{key}-page"
            subprocess.run(["pdftoppm", "-png", "-f", "1", "-l", "1", "-singlefile", "-scale-to", str(THUMB_SIZE),
                            str(path), str(tmp)], check=False, capture_output=True)
            if tmp.with_suffix(".png").exists():
                Image.open(tmp.with_suffix(".png")).convert("RGB").save(thumb, "JPEG", quality=80)
                tmp.with_suffix(".png").unlink()
        rec = {"src": f"media/docs/{key}.pdf", "thumb": f"media/thumb/{key}.jpg" if thumb.exists() else None,
               "caption": caption, "kind": "pdf", "original": ident}
        self.done[ident] = rec
        return dict(rec)

    def add_crop(self, src: str, box: list, turn: int, caption: str) -> dict:
        """One photo cut out of a page (see photo_crops.py)."""
        def load():
            im = ImageOps.exif_transpose(Image.open(SOURCE_DIR / src))
            rot = ROTATE.get(Path(src).stem)
            if rot:
                im = im.rotate(rot, expand=True)
            w, h = im.size
            l, t, r, b = box
            im = im.crop((round(w * l / 100), round(h * t / 100), round(w * r / 100), round(h * b / 100)))
            return im.rotate(turn, expand=True) if turn else im
        ident = f"crop:{Path(src).stem}:{','.join(f'{v:g}' for v in box)}:{turn}"
        return self.add_bytes(ident, load, caption, kind="photo", upright=True)


# ---------------------------------------------------------------------------
# family-group-sheet parser
# ---------------------------------------------------------------------------
PERSON_HEAD = re.compile(r"^(HUSBAND|WIFE'S FULL MAIDEN NAME|MOTHER'S FULL MAIDEN NAME[^:]*|Wife's full maiden name):\s*(.*)$")
FACT_LINE = re.compile(r"^\s{2,}([A-Za-z'. ]+?):\s*(.*)$")
CHILD_LINE = re.compile(r"^\s*(\d+)\)\s*(.*)$")


def parse_person(name: str, facts: list[tuple[str, str]]) -> dict | None:
    name = name.strip()
    if not name or name.lower().startswith("(blank"):
        return None
    out = []
    for label, value in facts:
        value = value.strip()
        if not value or value.lower() in {"(blank)", "—"}:
            continue
        out.append([FACT_LABELS.get(label, label), value])
    d = {"name": name, "facts": out}
    born = next((v for k, v in out if k == "Born"), None)
    died = next((v for k, v in out if k == "Died"), None)
    d["born"] = year_of(born)
    d["died"] = year_of(died)
    d["father"] = next((v for k, v in facts if k in ("His father", "Her father")), None)
    d["mother"] = next((v for k, v in facts if k == "Mother's maiden name"), None)
    return d


def parse_child(num: int, body: str) -> dict:
    parts = [p.strip() for p in re.split(r"\s+—\s+", body)]
    name = parts[0]
    sex = ""
    rest = parts[1:]
    if rest and re.fullmatch(r"[MF?]", rest[0]):
        sex = rest[0]
        rest = rest[1:]
    spouse = None
    digit_parts = [p for p in rest if re.search(r"\d", p)]
    if len(digit_parts) >= 2 and rest and not re.search(r"\d", rest[-1]):
        spouse = rest[-1]
    details = " — ".join(rest)
    ys = years_in(rest[0]) if rest else []
    born = ys[0] if ys else None
    died = None
    m = re.search(r"Died\s+[^;—]*?\b(1[5-9]\d\d|20[0-4]\d)\b", details)
    if m:
        died = int(m.group(1))
    return {"n": num, "name": name, "sex": sex, "details": details, "spouse": spouse,
            "born": born, "died": died, "deceased": bool(died) or "Deceased" in details or "Died" in details}


def parse_sheet(text: str) -> dict:
    lines = text.splitlines()
    husband = wife = None
    children: list[dict] = []
    i = 0
    start = next((k for k, l in enumerate(lines) if l.startswith("HUSBAND:")), None)
    if start is None:
        return {"husband": None, "wife": None, "children": [], "parsed": False}
    i = start
    current = None
    people: dict[str, tuple[str, list]] = {}
    while i < len(lines):
        line = lines[i]
        m = PERSON_HEAD.match(line)
        if m:
            role = "husband" if m.group(1) == "HUSBAND" else "wife"
            if role in people:  # a second sheet in the same file — stop
                break
            people[role] = (m.group(2), [])
            current = role
            i += 1
            continue
        if line.startswith("CHILDREN"):
            current = None
            i += 1
            while i < len(lines):
                cm = CHILD_LINE.match(lines[i])
                if cm:
                    children.append(parse_child(int(cm.group(1)), cm.group(2)))
                elif lines[i].strip() == "" or lines[i].startswith("   "):
                    pass
                else:
                    break
                i += 1
            break
        fm = FACT_LINE.match(line)
        if fm and current:
            people[current][1].append((fm.group(1).strip(), fm.group(2)))
        elif line.strip() == "":
            current = current  # blank line inside a block is fine
        i += 1
    if "husband" in people:
        husband = parse_person(*people["husband"])
    if "wife" in people:
        wife = parse_person(*people["wife"])
    return {"husband": husband, "wife": wife, "children": children, "parsed": True}


def source_pages(text: str) -> list[str]:
    head = "\n".join(text.splitlines()[:4])
    return re.findall(r"IMG_\d{4}", head)


# An "UPDATES" section at the end of a family sheet records what was changed
# after the binder was transcribed, and when. Each entry is a date followed by
# indented lines naming what changed (not the new information itself — that
# goes in the sheet):
#   UPDATES (newest first)
#   - 24 November 2026
#     Updated: Kyle Dalaine Harmon — marriage date, marriage place, spouse
#     Added: Kyle & Kristal Harmon family — Kyle's own family page
# The first word is Added, Updated, Corrected or Removed; "who — what" after it.
UPDATE_HEAD = re.compile(r"^UPDATES\b")
UPDATE_DATE = re.compile(r"^(\d{1,2}\s+[A-Za-z]+\.?,?\s+\d{4})\s*(?:[—–:-]\s*(.*))?$")
UPDATE_ITEM = re.compile(r"^(Added|Updated|Corrected|Removed)\s*:\s*(.+)$", re.I)


def update_date(s: str) -> str:
    """'24 November 2026' -> '2026-11-24' (for sorting); '' if it can't be read."""
    s = re.sub(r"[.,]", "", s).strip()
    for fmt in ("%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def section_entries(text: str, head: re.Pattern) -> list[list[str]]:
    """The '- …' entries under a section heading, each as [first line,
    indented lines…]; the section ends at the next unindented, non-entry line."""
    out: list[list[str]] = []
    inside = False
    for line in text.splitlines():
        if head.match(line):
            inside = True
            continue
        if not inside or not line.strip():
            continue
        if line.lstrip().startswith("- "):
            out.append([line.strip()[2:].strip()])
        elif line[:1] in (" ", "\t") and out:
            out[-1].append(line.strip())
        else:
            inside = False
    return out


def parse_update_item(s: str) -> dict:
    m = UPDATE_ITEM.match(s)
    action, rest = (m.group(1).capitalize(), m.group(2)) if m else ("", s)
    subject, _, detail = rest.partition(" — ")
    return {"action": action, "subject": subject.strip(), "detail": detail.strip()}


def parse_updates(text: str) -> list[dict]:
    out: list[dict] = []
    for first, *rest in section_entries(text, UPDATE_HEAD):
        m = UPDATE_DATE.match(first)
        if not m:
            continue
        lines = ([m.group(2)] if m.group(2) else []) + rest
        items = [parse_update_item(l) for l in lines if l.strip()]
        if items:
            out.append({"date": m.group(1).strip(), "iso": update_date(m.group(1)), "items": items})
    return out


# A "PHOTOS" section gives captions to the family's photo files, and can tag
# the people in each one (an indented "People:" line, names separated by commas):
#   PHOTOS
#   - Photo 1 — Kyle, Mason and Kristal Harmon in Poznań, Poland (2026)
#     People: Kyle Harmon, Kristal Harmon, Mason Harmon
# A tagged photo is also shown on the pages of every family a tagged person
# grew up in or started (see tag_people()).
PHOTOS_HEAD = re.compile(r"^PHOTOS\b")
PEOPLE_LINE = re.compile(r"^(?:People|Tagged|In (?:this )?photo)\s*:\s*(.*)$", re.I)


def parse_photo_notes(text: str) -> dict[str, dict]:
    notes = {}
    for lines in section_entries(text, PHOTOS_HEAD):
        caption = [l for l in lines if not PEOPLE_LINE.match(l)]
        people = [n.strip() for l in lines if (pm := PEOPLE_LINE.match(l)) for n in pm.group(1).split(",") if n.strip()]
        m = re.match(r"^(Photo\s+\d+)\s*[—–:-]\s*(.+)$", " ".join(caption), re.I)
        if m:
            notes[m.group(1).lower()] = {"note": m.group(2).strip(), "people": people}
    return notes


# A "DOCUMENTS" section names the family's document files (files whose name
# contains "Document", PDFs, or anything in a "Documents" folder):
#   DOCUMENTS
#   - Document 1 — Marriage certificate, Santa Barbara, California, 2 July 2012
DOCUMENTS_HEAD = re.compile(r"^DOCUMENTS\b")


def parse_document_notes(text: str) -> dict[str, str]:
    notes = {}
    for lines in section_entries(text, DOCUMENTS_HEAD):
        label, sep, note = " ".join(lines).partition(" — ")
        if sep and note.strip():
            notes[label.strip().lower()] = note.strip()
    return notes


def is_document_file(path: Path) -> bool:
    return path.suffix.lower() == ".pdf" or bool(re.search(r"\bdocument\b", path.stem, re.I))


def read_story_file(path: Path) -> tuple[str, str, str]:
    """A story .txt: first line the title, lines up to the first blank line the
    source, the rest the story itself."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    head: list[str] = []
    while lines and lines[0].strip():
        head.append(lines.pop(0).strip())
    title = head[0] if head else path.stem
    return title, " ".join(head[1:]), "\n".join(lines).strip()


def transcription_for_page(text: str, page: str) -> str:
    """The part of a family sheet that transcribes one page, e.g. the block under
    "APPLICANT'S AFFIDAVIT (IMG_0127) — …" or a "- IMG_0278: …" line."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if i < 4 or page not in line:
            continue
        if line.lstrip().startswith("- "):
            return line.split(":", 1)[1].strip() if ":" in line else line.strip()[2:]
        block = [line.strip()]
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                break
            block.append(nxt.rstrip())
        return "\n".join(block)
    return ""


# ---------------------------------------------------------------------------
# Word document
# ---------------------------------------------------------------------------
def read_docx(media: MediaStore) -> list[dict]:
    d = docx.Document(str(DOCX_PATH))
    rels = d.part.related_parts
    sections: list[dict] = []
    part = None
    cur = None
    for p in d.paragraphs:
        style = p.style.name
        text = p.text.strip()
        if style.startswith("Heading 1"):
            part = text
            continue
        if style.startswith("Heading 2"):
            cur = {"part": part, "heading": text, "lines": [], "images": [], "photo": None}
            sections.append(cur)
            continue
        if cur is None:
            continue
        for blip in p._p.findall(".//" + qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            blob = rels[rid].blob
            cur["images"].append(blob)
        if not text:
            continue
        m = re.match(r"Photo:\s*(IMG_\d{4})", text)
        if m:
            cur["photo"] = m.group(1)
            continue
        if text == "Transcription":
            continue
        cur["lines"].append(text)

    out = []
    for s in sections:
        imgs = []
        for k, blob in enumerate(s["images"]):
            ident = f"docx:{s['photo'] or s['heading']}:{k}"
            imgs.append(media.add_bytes(ident, lambda b=blob: Image.open(io.BytesIO(b)),
                                        caption=f"{s['heading']} ({s['photo']})", kind="page"))
        out.append({"part": s["part"], "heading": s["heading"], "photo": s["photo"],
                    "text": "\n".join(s["lines"]), "images": imgs})
    return out


def join_story_parts(texts: list[str]) -> str:
    """Join the pages of one story; a page that ends mid-sentence runs on into the next."""
    out = ""
    for t in texts:
        t = t.strip()
        if not out:
            out = t
        elif re.search(r"[.!?\"”')]\s*$", out):
            out += "\n\n" + t
        else:
            out += " " + t
    return out


def docx_record(title: str, group: str, sections: list[dict]) -> dict:
    """A Word-document item for the Transcriptions section: one or more pages
    (text and page pictures) combined into a single entry."""
    pages = [s["photo"] for s in sections if s["photo"]]
    if len(sections) == 1:
        text = sections[0]["text"]
    else:
        text = "\n\n".join(f"[{s['heading']} — page {s['photo']}]\n{s['text']}" for s in sections)
    return {"source": f"Nieuwenhuis Family Tree.docx — {sections[0]['part']} ({', '.join(pages)})",
            "title": title, "group": group, "pages": pages, "text": text,
            "images": [im for s in sections for im in s["images"]]}


def docx_targets(sec: dict) -> list[str]:
    part = sec["part"] or ""
    h = sec["heading"]
    if part.startswith("Part 2"):
        found = []
        for key, fam in KLAAS_CHILDREN.items():
            if re.search(rf"\b{key}\b", h) and fam not in found:
                found.append(fam)
        return found
    for key, fams in DOCX_PHOTO_PAGES.items():
        if key in h:
            return fams
    return []


# ---------------------------------------------------------------------------
# main build
# ---------------------------------------------------------------------------
def collect_family_folders() -> dict[str, list[Path]]:
    """Every folder in the binder that holds a family sheet (.txt named like the folder)."""
    groups: dict[str, list[Path]] = {}
    for txt in sorted(BINDER_DIR.rglob("*.txt")):
        if txt.parent == BINDER_DIR:
            continue  # loose stories handled separately
        if txt.stem != txt.parent.name:
            continue
        groups.setdefault(txt.stem.strip(), []).append(txt.parent)
    return groups


def build(force: bool) -> None:
    media = MediaStore(force)
    groups = collect_family_folders()
    print(f"Found {len(groups)} families in {sum(len(v) for v in groups.values())} folders")

    families: dict[str, dict] = {}
    for title, folders in groups.items():
        sheets = []
        for folder in folders:
            txt = folder / f"{folder.name}.txt"
            text = txt.read_text(encoding="utf-8", errors="replace")
            sheets.append((folder, text, parse_sheet(text)))
        # the most complete sheet is the primary one
        sheets.sort(key=lambda s: (s[2]["parsed"], len(s[2]["children"]), len(s[1])), reverse=True)
        primary = sheets[0][2]
        fid = slugify(title)
        fam = {
            "id": fid,
            "title": title,
            "husband": primary["husband"],
            "wife": primary["wife"],
            "children": primary["children"],
            "branch": None,
            "folders": [str(f.relative_to(SOURCE_DIR)) for f, _, _ in sheets],
            "records": [],
            "photos": [],
            "pages": [],
            "stories": [],
            "parents": [],
            "updates": [],
            "documents": [],
        }
        photo_notes: dict[str, dict] = {}
        doc_notes: dict[str, str] = {}
        for _, text, _ in sheets:
            photo_notes.update(parse_photo_notes(text))
            doc_notes.update(parse_document_notes(text))
        for folder, text, _ in sheets:
            fam["updates"].extend(parse_updates(text))
            rel = folder.relative_to(BINDER_DIR)
            fam["branch"] = fam["branch"] or (rel.parts[0] if len(rel.parts) > 1 else "Ancestors")
            fam["records"].append({"source": str(folder.relative_to(SOURCE_DIR)), "pages": source_pages(text), "text": text})
            docs_dir = folder / "Documents"
            doc_files = [f for f in sorted(folder.iterdir()) if f.is_file() and f.suffix.lower() in DOC_TYPES and is_document_file(f)]
            if docs_dir.is_dir():
                doc_files += [f for f in sorted(docs_dir.iterdir()) if f.is_file() and f.suffix.lower() in DOC_TYPES]
            order = list(doc_notes)                     # the order they are listed in the DOCUMENTS section
            doc_files.sort(key=lambda f: order.index(k) if (k := f.stem.replace(f"{title} ", "").strip().lower()) in order else len(order))
            for doc in doc_files:
                label = doc.stem.replace(f"{title} ", "").strip()
                name = doc_notes.get(label.lower()) or label
                rec = media.add_pdf(doc, caption=name) if doc.suffix.lower() == ".pdf" else media.add_file(doc, caption=name, kind="document")
                tr = doc.with_suffix(".txt")            # a .txt with the same name is its transcription
                fam["documents"].append({"title": name, "kind": "PDF" if doc.suffix.lower() == ".pdf" else "",
                                         "source": str(doc.relative_to(SOURCE_DIR)),
                                         "text": tr.read_text(encoding="utf-8").strip() if tr.exists() else "",
                                         "images": [] if rec["kind"] == "pdf" else [rec],
                                         "pdf": rec if rec["kind"] == "pdf" else None})
            # any other .txt in the folder is a story; "<story> Pg 1.jpg" etc. are its typed or written pages
            story_pages: list[Path] = []
            for st_file in sorted(folder.glob("*.txt")):
                if st_file.stem == folder.name:
                    continue
                st_title, st_source, st_text = read_story_file(st_file)
                pages = [f for f in sorted(folder.iterdir()) if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic")
                         and re.match(rf"{re.escape(st_file.stem)}\s+(pg|page)\s*\d+$", f.stem, re.I)]
                pages.sort(key=lambda f: int(re.search(r"(\d+)$", f.stem).group(1)))
                story_pages += pages
                imgs = [media.add_file(f, caption=f"{st_title} — page {i + 1}", kind="page") for i, f in enumerate(pages)]
                rel = str(st_file.relative_to(SOURCE_DIR))
                fam["stories"].append({"title": st_title, "source": st_source or rel, "text": st_text, "images": [],
                                       "note": "The original pages are in the Transcriptions section." if imgs else ""})
                fam["records"].append({"source": rel, "title": st_title, "pages": [], "text": st_text, "images": imgs})
            for img in sorted(folder.iterdir()):
                if img in doc_files or img in story_pages or not img.is_file():
                    continue
                if img.suffix.lower() in (".jpg", ".jpeg", ".png"):
                    cap = img.stem.replace(f"{title} ", "").strip()
                    note = photo_notes.get(cap.lower()) or {}
                    caption = f"{title} — {cap}" + (f": {note['note']}" if note.get("note") else "")
                    rec = media.add_file(img, caption=caption, kind="photo")
                    if note.get("people"):
                        rec["tagNames"] = note["people"]    # resolved by place_photos()
                    fam["photos"].append(rec)
                elif img.suffix.lower() == ".heic":
                    fam["pages"].append(media.add_file(img, caption=f"Binder page {img.stem}", kind="page"))
        # a family kept in two folders may carry the same update in both sheets
        fam["updates"] = list({json.dumps([u["date"], u["items"]]): u for u in fam["updates"]}.values())
        fam["updates"].sort(key=lambda u: u["iso"], reverse=True)  # newest first
        families[fid] = fam
    print(f"Images so far: {len(media.done)}")

    by_title = {f["title"]: f for f in families.values()}

    # ---- loose stories -------------------------------------------------
    misc_pages = []
    for st in LOOSE_STORIES:
        text = (SOURCE_DIR / st["file"]).read_text(encoding="utf-8", errors="replace")
        imgs = [media.add_file(SOURCE_DIR / p, caption=st["title"]) for p in st["images"] if (SOURCE_DIR / p).exists()]
        story = {"title": st["title"], "source": st["source"], "text": text.strip(), "images": imgs}
        for t in st["families"]:
            if t in by_title:
                by_title[t]["stories"].append(story)

    # images only found inside the zip downloads (never extracted)
    on_disk = {p.name for p in SOURCE_DIR.rglob("*.HEIC") if ".venv" not in p.parts}
    for z in list(SOURCE_DIR.glob("*.zip")) + list(BINDER_DIR.glob("*.zip")):
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                base = Path(name).name
                if base.upper().endswith(".HEIC") and base not in on_disk:
                    on_disk.add(base)
                    data = zf.read(name)
                    rec = media.add_bytes(f"{z.name}:{name}", lambda d=data: Image.open(io.BytesIO(d)),
                                          caption=f"{base} (only found in {z.name})")
                    misc_pages.append(rec)
                    print(f"  extra image from zip: {base}")
    # IMG_0296 is a second photo of binder page 118 (Klaas & Grace story)
    for rec in list(misc_pages):
        if "IMG_0296" in rec["original"]:
            rec["caption"] = "Binder page 118 — Klaas and Grace Nieuwenhuis (second photo)"
            by_title["Klaas & Grace Nieuwenhuis"]["pages"].append(rec)
            misc_pages.remove(rec)

    # ---- Word document -------------------------------------------------
    print("Reading the Word document…")
    sections = read_docx(media)
    register = [s for s in sections if (s["part"] or "").startswith("Part 1")]
    others = [s for s in sections if not (s["part"] or "").startswith("Part 1")]

    def as_story(s: dict, prefix: str) -> dict:
        return {"title": f"{prefix}: {s['heading']}", "source": f"Nieuwenhuis Family Tree.docx — {s['part']} ({s['photo']})",
                "text": s["text"], "images": s["images"]}

    # Part 2 family histories, Part 1 register pages and Part 3 photo pages are
    # records, shown under Transcriptions; multi-page ones are combined into one
    # entry per family. Part 4 (Grandma McIntyre's memories) is one story.
    person_of = {fam: key for key, fam in KLAAS_CHILDREN.items()}
    histories: dict[str, list] = {}
    memories: dict[str, list] = {}
    for idx, s in enumerate(others):
        part = s["part"] or ""
        targets = [t for t in docx_targets(s) if t in by_title]
        for t in docx_targets(s):
            if t not in by_title:
                print(f"  ! docx target not found: {t}")
        if part.startswith("Part 2"):
            for t in targets:
                key = person_of.get(t, "")
                m = re.search(rf"\b{re.escape(key)}\s*\((\d+)\)", s["heading"]) if key else None
                histories.setdefault(t, []).append((int(m.group(1)) if m else 0, idx, s))
        elif part.startswith("Part 4"):
            for t in targets:
                memories.setdefault(t, []).append(s)
        elif part.startswith("Part 3") and any(d["story"] in s["heading"] for d in DOCUMENT_STORIES):
            story = as_story(s, "Photo page")
            story["title"] = s["heading"]
            for t in targets:                       # moved to Documents by place_documents()
                by_title[t]["stories"].append(story)
        elif part.startswith("Part 3"):
            rec = docx_record(s["heading"], "photo page", [s])
            for t in targets:
                by_title[t]["records"].append(rec)
        else:
            story = as_story(s, part)
            for t in targets:
                by_title[t]["stories"].append(story)

    for t, items in histories.items():
        items.sort(key=lambda x: (x[0], x[1]))
        who = "Klaas & Grace" if person_of.get(t) == "Klaas" else person_of.get(t, t)
        by_title[t]["records"].append(docx_record(f"Family History (c. 1987): {who}", "history", [s for _, _, s in items]))

    for t, parts in memories.items():
        title = re.sub(r"\s*\(\d+\).*$", "", parts[0]["heading"])
        notes = [m.group(1) for p_ in parts if (m := re.search(r"\(\d+\)\s*-\s*(.+)$", p_["heading"]))]
        by_title[t]["stories"].append({
            "title": title,
            "source": f"Nieuwenhuis Family Tree.docx — {parts[0]['part']} ({', '.join(p_['photo'] for p_ in parts if p_['photo'])})"
                      + (f"; written down by {notes[0]}" if notes else ""),
            "text": join_story_parts([p_["text"] for p_ in parts]),
            "images": [im for p_ in parts for im in p_["images"]]})

    # register pages → Klaas & Grace + any family whose couple appears on the page,
    # combined into one "Family Register" entry per family, in page order
    klaas = by_title["Klaas & Grace Nieuwenhuis"]
    register_pages: dict[str, list] = {}
    for s in register:
        register_pages.setdefault(klaas["id"], []).append(s)
        lower = s["text"].lower()
        for fam in families.values():
            if fam is klaas:
                continue
            people = [p for p in (fam["husband"], fam["wife"]) if p]
            if not people:
                continue
            ok = True
            for p in people:
                toks = name_tokens(p["name"])
                if len(toks) < 2:
                    ok = False
                    break
                pat = rf"\b{re.escape(toks[0].lower())}\b[^\n]*\b{re.escape(toks[-1].lower()[:5])}"
                if not re.search(pat, lower):
                    ok = False
                    break
            if ok:
                register_pages.setdefault(fam["id"], []).append(s)
    for fid, pages in register_pages.items():
        knum = lambda s_: int(m.group(1)) if (m := re.search(r"K-(\d+)", s_["heading"])) else 99
        pages.sort(key=knum)
        nums = [f"K-{knum(s_)}" for s_ in pages]
        label = (f"page {nums[0]}" if len(nums) == 1 else
                 f"typed pages {nums[0]} to {nums[-1]}" if len(nums) == knum(pages[-1]) - knum(pages[0]) + 1 else
                 "pages " + ", ".join(nums))
        families[fid]["records"].append(docx_record(f"Family Register ({label})", "register", pages))

    # ---- link families into a tree ----------------------------------------
    link_families(families)

    # ---- surnames for display names of children ----------------------------
    surnames = set()
    for fam in families.values():
        for p in (fam["husband"], fam["wife"]):
            if p:
                surnames.add(last_name(p["name"]))
        for c in fam["children"]:
            if c.get("spouse"):
                surnames.add(last_name(c["spouse"]))
    surnames.discard("")
    for fam in families.values():
        sur = fam["husband"]["name"] if fam["husband"] else (fam["wife"]["name"] if fam["wife"] else fam["title"])
        sur_tok = name_tokens(sur)[-1] if name_tokens(sur) else ""
        for c in fam["children"]:
            toks = name_tokens(c["name"])
            raw = re.sub(r"\(.*?\)", "", c["name"]).strip()
            # Already a full name if it ends in the family surname, or has 3+ words
            # ending in a known surname (e.g. a stepchild's own surname). A
            # two-word name like "Kenneth Lee" is first + middle, even though
            # "Lee" is somebody's surname elsewhere in the tree.
            last = norm(toks[-1]) if toks else ""
            if toks and len(toks) >= 2 and (last == norm(sur_tok) or (len(toks) >= 3 and last in surnames)):
                c["full"] = raw
            else:
                m = re.match(r"^(.*?)\s+(Jr\.?|Sr\.?|II|III)$", raw)
                c["full"] = f"{m.group(1)} {sur_tok} {m.group(2)}" if m else f"{raw} {sur_tok}".strip()

    # ---- lines (tree colors): two for a family where two lines join -----------------
    for fam in families.values():
        fam["lines"] = family_lines(families, fam)

    # ---- photos: cut-outs from photo pages, and photos shared with related families
    place_photos(families, media)
    number_photos(families)
    place_documents(families)

    # ---- sort key / years ---------------------------------------------------
    for fam in families.values():
        ys = [p["born"] for p in (fam["husband"], fam["wife"]) if p and p.get("born")]
        fam["born"] = min(ys) if ys else None
        marr = None
        for p in (fam["husband"], fam["wife"]):
            if p:
                for k, v in p["facts"]:
                    if k == "Married":
                        marr = marr or year_of(v)
        fam["married"] = marr

    # Transcriptions order: family sheets, family histories, register, story pages, photo pages
    rank = {"history": 1, "register": 2, "photo page": 4}
    for fam in families.values():
        fam["records"].sort(key=lambda r: rank.get(r.get("group"), 3 if r.get("title") else 0))

    # de-duplicate stories on a family
    for fam in families.values():
        seen = set()
        uniq = []
        for st in fam["stories"]:
            if st["title"] in seen:
                continue
            seen.add(st["title"])
            uniq.append(st)
        fam["stories"] = uniq

    roots = [f["id"] for f in families.values() if not f["parents"]]
    order = {slugify(t): i for i, t in enumerate(ROOT_ORDER)}
    roots.sort(key=lambda r: (order.get(r, 99), families[r]["born"] or 9999))

    out = {
        "title": "Our Family Tree",
        "subtitle": "The McIntyre, Nieuwenhuis & Van Gerpen families",
        "families": list(families.values()),
        "roots": roots,
        "miscPages": misc_pages,
        "sources": {
            "binder": "Moms binder",
            "document": DOCX_PATH.name,
        },
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "family.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    # the same data as a script, so Family Tree Program.html also works when opened straight from disk
    # (browsers block reading family.json from a file:// page)
    (DATA / "family.js").write_text(
        "window.FAMILY_DATA = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    nlinks = sum(len(f["parents"]) for f in families.values())
    print(f"Wrote {DATA / 'family.json'}: {len(families)} families, {nlinks} parent links, roots={roots}")
    print(f"Images: {len(media.done)} total, {media.count} converted this run")


def spouse_tag(fam: dict, role: str) -> dict | None:
    """A tag for the husband or wife of a family: who they are and where to find them."""
    p = fam[role]
    if not p:
        return None
    link = next((x for x in fam["parents"] if x["role"] == role), None)
    return {"name": p["name"], "family": fam["id"],
            "parent": link["familyId"] if link else None, "child": link["child"] if link else None}


def child_tag(families: dict[str, dict], parent: dict, idx: int) -> dict:
    c = parent["children"][idx]
    own = next((x for x in c.get("familyIds", []) if x in families), None)
    return {"name": c.get("full") or c["name"], "family": own, "parent": parent["id"], "child": idx}


def tag_families(tag: dict, families: dict[str, dict]) -> list[str]:
    """The pages a tagged person's photos belong on: the family they grew up in
    and every family they started."""
    out = [tag["parent"]] if tag.get("parent") else []
    if tag.get("parent") is not None and tag.get("child") is not None:
        out += [x for x in families[tag["parent"]]["children"][tag["child"]].get("familyIds", []) if x in families]
    if tag.get("family"):
        out.append(tag["family"])
    return list(dict.fromkeys(out))


def person_families(families: dict[str, dict], ref: str, tags: list | None = None) -> list[str]:
    """Family pages a person (or couple) in a photo belongs on: the family they
    grew up in and the family they started. See photo_crops.py for the forms.
    When `tags` is given, a tag for each person the ref names is added to it."""
    fid, _, rest = ref.partition(":")
    fam = families.get(fid)
    if not fam:
        print(f"  ! photo_crops: unknown family {fid!r}")
        return []
    kind, _, names = rest.partition(":")
    out = [fid]

    def grew_up_in(role: str) -> list[str]:
        return [p["familyId"] for p in fam["parents"] if p["role"] == role]

    if not kind:                                   # the couple
        out += grew_up_in("husband") + grew_up_in("wife")
        if tags is not None:
            tags += [t for t in (spouse_tag(fam, "husband"), spouse_tag(fam, "wife")) if t]
    elif kind in ("husband", "wife"):
        out += grew_up_in(kind)
        if tags is not None and (t := spouse_tag(fam, kind)):
            tags.append(t)
    elif kind in ("child", "grandchild", "greatgrandchild"):
        out = []
        depth = {"child": 1, "grandchild": 2, "greatgrandchild": 3}[kind]
        level = [fam]
        for _ in range(depth - 1):                 # the generation the children belong to
            level = [families[x] for f in level for c in f["children"] for x in c.get("familyIds", []) if x in families]
        for name in [n.strip() for n in names.split(",") if n.strip()]:
            first, _, initial = name.partition(" ")       # "Larry B." or "Roderick Brokofsky"
            initial = norm(initial)
            hits = []
            for parent in level:
                for c in parent["children"]:
                    toks = name_tokens(c.get("full") or c["name"])
                    if not toks or not similar(norm(toks[0]), norm(first)):
                        continue
                    if initial and not norm(toks[-1]).startswith(initial):
                        continue
                    hits.append((parent, c))
            if not hits:
                print(f"  ! photo_crops: no {kind} named {name!r} under {fid}")
            elif len(hits) > 1:
                print(f"  ! photo_crops: {name!r} matches {len(hits)} {kind}ren under {fid}; using all")
            for parent, c in hits:
                out += [parent["id"]] + list(c.get("familyIds", []))
                if tags is not None:
                    tags.append(child_tag(families, parent, parent["children"].index(c)))
    else:
        print(f"  ! photo_crops: can't read {ref!r}")
    return list(dict.fromkeys(out))


def everyone(families: dict[str, dict]) -> list[dict]:
    """Every person in the tree once, as a tag plus the names they can be tagged
    by (a wife also by her husband's surname, a married daughter by both)."""
    people: dict[tuple, dict] = {}
    for fam in families.values():
        for i, c in enumerate(fam["children"]):
            people[(fam["id"], i)] = {"tag": child_tag(families, fam, i), "names": [c.get("full") or c["name"]]}
    for fam in families.values():
        husband = fam["husband"]
        for role in ("husband", "wife"):
            t = spouse_tag(fam, role)
            if not t:
                continue
            key = (t["parent"], t["child"]) if t["parent"] else (fam["id"], role)
            person = people.setdefault(key, {"tag": t, "names": []})
            names = [t["name"]] + [v for k, v in fam[role]["facts"] if k == "Married name"]
            if role == "wife" and husband and name_tokens(husband["name"]):
                toks = name_tokens(t["name"])
                names.append(" ".join(toks[:-1] + [name_tokens(husband["name"])[-1]]))   # her married name
            person["names"] += [n for n in names if n not in person["names"]]
    return list(people.values())


def name_matches(tag: str, name: str) -> bool:
    """'Kyle Harmon' or 'Kyle D. Harmon' matches 'Kyle Dalaine Harmon'; a single
    first name ('Mason') matches any first name."""
    want, have = [norm(t) for t in name_tokens(tag)], [norm(t) for t in name_tokens(name)]
    if not want or not have or not similar(want[0], have[0]):
        return False
    if len(want) == 1:
        return True
    if want[-1] != have[-1]:
        return False
    middles = have[1:-1]
    return all(any(m.startswith(w) for m in middles) for w in want[1:-1])


def tag_people(families: dict[str, dict], home: str, names: list[str], people: list[dict]) -> list[dict]:
    """Turn the names tagged on a family's photo into people in the tree. When a
    name fits more than one person, the ones in or next to the photo's own
    family win (its couple, their children, the families they grew up in)."""
    fam = families[home]
    near = {home} | {p["familyId"] for p in fam["parents"]}
    tags = []
    for name in names:
        hits = [p["tag"] for p in people if any(name_matches(name, n) for n in p["names"])]
        close = [t for t in hits if near & set(tag_families(t, families))]
        hits = close or ([] if len(name_tokens(name)) == 1 else hits)
        if not hits:
            print(f"  ! photo tags ({fam['title']}): nobody in the tree is called {name!r}")
            continue
        if len(hits) > 1:
            print(f"  ! photo tags ({fam['title']}): {name!r} could be {len(hits)} people "
                  f"({', '.join(h['name'] for h in hits)}); tagged all of them — add a middle name to choose")
        tags += [dict(t, name=name) for t in hits]
    return tags


def unique_tags(tags: list[dict]) -> list[dict]:
    return list({(t["family"], t["parent"], t["child"]): t for t in tags}.values())


def place_photos(families: dict[str, dict], media: "MediaStore") -> None:
    # people tagged in a family's own photos (a "People:" line in its PHOTOS section)
    people = everyone(families)
    for fam in families.values():
        for photo in fam["photos"]:
            if photo.get("tagNames"):
                photo["tags"] = unique_tags(tag_people(families, fam["id"], photo.pop("tagNames"), people))
    # every family's own photos also appear where the husband and wife grew up,
    # and on the pages of everyone tagged in them
    for fam in list(families.values()):
        for photo in [p for p in fam["photos"] if not p.get("from")]:
            targets = person_families(families, fam["id"])[1:]
            for t in photo.get("tags", []):
                targets += tag_families(t, families)
            for target in dict.fromkeys(targets):
                if target != fam["id"]:
                    families[target]["photos"].append(dict(photo, **{"from": fam["title"]}))
    # photos cut out of photo pages and binder pages
    for crop in CROPS:
        if not (SOURCE_DIR / crop["src"]).exists():
            print(f"  ! photo_crops: {crop['src']} is missing — skipped {crop['caption']!r}")
            continue
        page = re.search(r"IMG_\d{4}", crop["src"])
        if not page:
            where = f"the “{Path(crop['src']).stem}” page"
        elif crop["src"].startswith(DOCX_PAGES):
            where = f"photo page {page.group(0)}"
        else:
            where = f"binder page {page.group(0)}"
        rec = media.add_crop(crop["src"], crop["box"], crop.get("turn", 0), crop["caption"])
        rec["source"] = where
        if crop.get("subcaption"):
            rec["subcaption"] = crop["subcaption"]
        targets, tags = [], []
        for ref in crop.get("people", []):
            targets += person_families(families, ref, tags)
        if crop.get("tagged"):                      # people tagged by name ("Kyle Harmon"), as on a family sheet
            home = crop.get("home") or (targets[0] if targets else None)
            if home in families:
                named = tag_people(families, home, crop["tagged"], people)
                tags += named
                for t in named:
                    targets += tag_families(t, families)
            else:
                print(f"  ! photo_crops: give {crop['caption']!r} a home family to tag people by name")
        if tags:
            rec["tags"] = unique_tags(tags)
        if not targets and crop.get("home"):
            targets = [crop["home"]]
        for fid in dict.fromkeys(targets):
            if fid in families:
                families[fid]["photos"].append(dict(rec))
    # cut-outs first after the family's own photos, then photos from related families
    for fam in families.values():
        seen, own, cuts, shared = set(), [], [], []
        for p in fam["photos"]:
            if p["src"] in seen:
                continue
            seen.add(p["src"])
            (shared if p.get("from") else cuts if p.get("source") else own).append(p)
        fam["photos"] = own + cuts + shared


def number_photos(families: dict[str, dict]) -> None:
    """Give every photo its permanent number (see PHOTO_NUMBERS)."""
    known = json.loads(PHOTO_NUMBERS.read_text(encoding="utf-8")) if PHOTO_NUMBERS.exists() else []
    by_source = {e["source"]: e for e in known}
    nxt = max((e["no"] for e in known), default=0) + 1
    described = set()
    for fam in families.values():
        for photo in fam["photos"]:
            e = by_source.get(photo["original"])
            if not e:
                e = by_source[photo["original"]] = {"no": nxt, "source": photo["original"]}
                nxt += 1
            if not photo.get("from") and photo["original"] not in described:   # where it lives, for the lookup
                described.add(photo["original"])
                if photo["original"].startswith("crop:"):
                    e["source"] = photo["original"]
                    e["where"] = f"photo_crops.py — cut from {photo.get('source', 'a page')}"
                e["family"] = fam["title"]
                e["caption"] = photo["caption"]
                e["tags"] = [t["name"] for t in photo.get("tags", [])]
            photo["no"] = e["no"]
    entries = sorted(by_source.values(), key=lambda e: e["no"])
    PHOTO_NUMBERS.write_text(json.dumps(entries, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def family_lines(families: dict[str, dict], fam: dict) -> list[str]:
    """The family line(s) a family belongs to, for its color bar on the tree.
    Where husband and wife both come from families in the tree (two lines
    joining, e.g. George McIntyre & Nellie Nieuwenhuis) it is [husband's line,
    wife's line]. A spouse whose parents are early ancestors is shown in the
    line named after this family's own branch (George McIntyre, Walter McIntyre)."""
    if len(fam["parents"]) < 2:
        return [fam["branch"]]
    side = {p["role"]: families[p["familyId"]]["branch"] for p in fam["parents"]}
    folder_lines = []
    for f in fam["folders"]:
        parts = Path(f).relative_to(BINDER_DIR.relative_to(SOURCE_DIR)).parts
        folder_lines.append(parts[0] if len(parts) > 1 else "Ancestors")
    own = [b for b in dict.fromkeys(folder_lines) if b not in side.values()]
    for role in ("husband", "wife"):
        if own and side.get(role) == "Ancestors":
            side[role] = own[0]
    lines = [side.get("husband") or fam["branch"], side.get("wife") or fam["branch"]]
    return lines if lines[0] != lines[1] else lines[:1]


def place_documents(families: dict[str, dict]) -> None:
    """Move pages and stories that are documents into the Documents sections."""
    for spec in DOCUMENT_PAGES:
        rec, text, origin = None, "", None
        for fam in families.values():
            for page in list(fam["pages"]):
                if spec["page"] in page["original"]:
                    rec, origin = rec or page, origin or fam
                    fam["pages"].remove(page)
        if not rec:
            print(f"  ! DOCUMENT_PAGES: page {spec['page']} not found")
            continue
        for r in origin["records"]:
            text = text or transcription_for_page(r["text"], spec["page"])
        doc = {"title": spec["title"], "kind": spec["kind"], "source": f"Binder page {spec['page']} ({origin['title']})",
               "text": text, "images": [dict(rec, caption=spec["title"])], "pdf": None}
        for fid in dict.fromkeys(t for ref in spec["people"] for t in person_families(families, ref)):
            families[fid]["documents"].append(doc)
    for spec in DOCUMENT_STORIES:
        story = None
        for fam in families.values():
            for st in list(fam["stories"]):
                if spec["story"] in st["title"]:
                    story = story or st
                    fam["stories"].remove(st)
        if not story:
            print(f"  ! DOCUMENT_STORIES: story {spec['story']!r} not found")
            continue
        doc = {"title": spec["title"], "kind": spec["kind"], "source": story["source"], "text": story["text"],
               "images": [dict(i, caption=spec["title"]) for i in story["images"]], "pdf": None}
        for fid in dict.fromkeys(t for ref in spec["people"] for t in person_families(families, ref)):
            families[fid]["documents"].append(doc)


def link_families(families: dict[str, dict]) -> None:
    """For each spouse, find the family they were born into (they appear there as a child)."""
    fams = list(families.values())
    for fam in fams:
        for role in ("husband", "wife"):
            person = fam[role]
            if not person:
                continue
            other = fam["wife" if role == "husband" else "husband"]
            pf, pl = first_name(person["name"]), last_name(person["name"])
            best = None
            for parent in fams:
                if parent is fam or not parent["children"]:
                    continue
                head = parent["husband"] or parent["wife"]
                p_sur = last_name(head["name"]) if head else ""
                for idx, c in enumerate(parent["children"]):
                    ctoks = name_tokens(c["name"])
                    if not ctoks or not similar(norm(ctoks[0]), pf):
                        continue
                    want_sex = "M" if role == "husband" else "F"
                    if c.get("sex") in ("M", "F") and c["sex"] != want_sex:
                        continue
                    score = 1
                    c_last = norm(ctoks[-1]) if len(ctoks) >= 3 else ""
                    surname_ok = similar(pl, p_sur) or bool(c_last and similar(pl, c_last))
                    father_ok = bool(person.get("father") and parent["husband"]
                                     and similar(first_name(person["father"]), first_name(parent["husband"]["name"]))
                                     and similar(last_name(person["father"]), last_name(parent["husband"]["name"])))
                    if not (surname_ok or father_ok):
                        continue  # need a family-name connection, not just a matching first name
                    if surname_ok:
                        score += 2
                    # middle names
                    ptoks = [norm(t) for t in name_tokens(person["name"])[1:-1]]
                    if len(ctoks) >= 2 and ptoks and similar(norm(ctoks[1]), ptoks[0]):
                        score += 2
                    if person.get("born") and c.get("born"):
                        score += 3 if person["born"] == c["born"] else -6
                    if person.get("father") and parent["husband"]:
                        f1 = first_name(person["father"])
                        if similar(f1, first_name(parent["husband"]["name"])):
                            score += 2
                    if person.get("mother") and parent["wife"]:
                        mt = [norm(t) for t in name_tokens(person["mother"])]
                        if first_name(parent["wife"]["name"]) in mt or last_name(parent["wife"]["name"]) in mt:
                            score += 1
                    if other and c.get("spouse"):
                        st = [norm(t) for t in name_tokens(c["spouse"])]
                        if first_name(other["name"]) in st or last_name(other["name"]) in st:
                            score += 2
                    if parent.get("husband") and parent["husband"].get("born") and person.get("born"):
                        if parent["husband"]["born"] >= person["born"]:
                            score -= 10
                    if best is None or score > best[0]:
                        best = (score, parent, idx)
            if best and best[0] >= 4:
                _, parent, idx = best
                c = parent["children"][idx]
                c.setdefault("familyIds", [])
                if fam["id"] not in c["familyIds"]:
                    c["familyIds"].append(fam["id"])
                fam["parents"].append({"role": role, "familyId": parent["id"], "child": idx})


SHARE_NAME = "2026 Family Tree v.1"      # default name of the shareable zip (and the folder inside it)
SHARE_NOTE = "HOW TO OPEN.txt"
SHARE_README = """OUR FAMILY TREE - HOW TO OPEN IT

1. Unzip this file (on Windows: right-click > Extract All; on a Mac: double-click it).
2. Open the "{name}" folder.
3. Double-click Family Tree Program.html. It opens in your web browser. No internet or
   installation is needed.

Keep everything in the folder together: Family Tree Program.html needs the css, js,
data and media folders next to it.

To send an update or a correction, use the "Add Update" button at the top
of the site.
"""


def make_share_zip(name: str = SHARE_NAME) -> Path:
    """Zip the finished website (public/) into one file that anyone can unzip and
    open: "<name>.zip" in the Family Tree folder. The site's files sit at the top
    of the zip, so Windows "Extract All" and a double-click on a Mac both give a
    single "<name>" folder with Family Tree Program.html directly inside."""
    dst = SOURCE_DIR / f"{name}.zip"
    files = sorted(p for p in PUBLIC.rglob("*") if p.is_file())
    with zipfile.ZipFile(dst, "w") as zf:
        zf.writestr(SHARE_NOTE, SHARE_README.format(name=name), compress_type=zipfile.ZIP_DEFLATED)
        for f in files:
            # photos are already compressed; only squeeze the text files
            kind = zipfile.ZIP_STORED if f.suffix.lower() in (".jpg", ".jpeg", ".png") else zipfile.ZIP_DEFLATED
            zf.write(f, f.relative_to(PUBLIC).as_posix(), compress_type=kind)
    print(f"Wrote {dst} ({dst.stat().st_size / 1048576:.0f} MB, {len(files)} files)")
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="re-convert every image")
    ap.add_argument("--zip", nargs="?", const=SHARE_NAME, metavar="NAME",
                    help=f'also package the website as "NAME.zip" in the Family Tree folder for sharing '
                         f'(default "{SHARE_NAME}")')
    args = ap.parse_args()
    build(args.force)
    if args.zip:
        make_share_zip(args.zip)
