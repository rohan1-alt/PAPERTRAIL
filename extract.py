"""Turn each format into ordered, independently comparable units."""

import base64
import hashlib
import re
import zipfile
from io import BytesIO
from pathlib import Path

import pymupdf as pdf
from docx import Document
from docx.table import Table
from PIL import Image


class Invalid(ValueError):
    pass


def clean(s):
    return " ".join(s.replace("\xad", "").split())


class Draft:
    def __init__(self, name, data):
        self.name = Path(name.replace("\\", "/")).name[:180]
        self.ext = Path(name).suffix.lower()
        self.blocks = []
        self.warnings = []
        self.refs = False
        self.size = 0
        self.images = 0
        if len(data) > 12 * 1024**2:
            raise Invalid("Each file must be 12 MB or smaller.")
        if self.ext == ".pdf":
            self.read_pdf(data)
        elif self.ext == ".docx":
            self.word(data)
        elif self.ext == ".tex":
            self.tex(data.decode("utf-8-sig"))
        else:
            raise Invalid("Choose a PDF, DOCX or UTF-8 TEX file.")
        if not self.blocks:
            raise Invalid("No readable content found. For scanned PDFs, run OCR first.")

    def add(self, s, loc, style="", kind="Text", image=None):
        s = clean(s)
        if not s:
            return
        if kind == "Text":
            if re.fullmatch(
                r"(?:[\d.IVX]+\s+)?(?:references|bibliography|works cited)\s*:?",
                s,
                re.IGNORECASE,
            ):
                self.refs = True
            elif re.match(r"appendix\b", s, re.IGNORECASE):
                self.refs = False
            elif self.refs:
                kind = "References"
            elif re.match(r"^(?:fig(?:ure)?\.?)\s*\d+", s, re.IGNORECASE):
                kind = "Figures"
            elif re.match(r"^table\s+[\dIVX]+", s, re.IGNORECASE):
                kind = "Tables"
        self.size += len(s)
        if len(self.blocks) >= 1500 or self.size > 350000 or len(s) > 30000:
            raise Invalid("Document too complex. Compare shorter sections.")
        self.blocks.append(
            {"text": s, "loc": loc, "style": style, "kind": kind, "image": image}
        )

    def picture(self, data, loc):
        self.images += 1
        if self.images > 60:
            raise Invalid("Limit of 60 images per file.")
        digest = hashlib.sha256(data).hexdigest()
        preview = None
        try:
            with Image.open(BytesIO(data)) as im:
                if im.width * im.height > 20000000:
                    raise ValueError()
                im = im.convert("RGBA")
                digest = hashlib.sha256(im.tobytes()).hexdigest()
                label = f"{im.width} × {im.height} px"
                im.thumbnail((420, 260))
                out = BytesIO()
                im.save(out, "PNG")
                preview = (
                    "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
                )
        except Exception:  # noqa: BLE001 - preserve a fallback for unsupported media
            label = "Embedded graphic"
            self.warnings.append(f"{loc} · Compared image bytes without preview.")
        self.add(f"{label} · {digest[:16]}", loc, kind="Figures", image=preview)

    def rows(self, rows, loc, style=""):
        for j, row in enumerate(rows, 1):
            self.add(
                " | ".join(clean(c or "") for c in row),
                f"{loc} · Row {j}",
                style,
                "Tables",
            )

    def word(self, data):
        with zipfile.ZipFile(BytesIO(data)) as archive:
            if (
                len(archive.infolist()) > 2000
                or sum(i.file_size for i in archive.infolist()) > 50000000
            ):
                raise Invalid("Expanded Word document exceeds limits.")
        doc = Document(BytesIO(data))
        for i, p in enumerate(doc.iter_inner_content(), 1):
            loc = f"Block {i}"
            if isinstance(p, Table):
                self.rows(
                    [[c.text for c in row.cells] for row in p.rows],
                    loc,
                    p.style.name if p.style else "",
                )
                continue
            styles = []
            for r in p.runs:
                if not r.text.strip():
                    continue
                f = r.font
                style = " ".join(
                    filter(
                        None,
                        [
                            f.name,
                            f"{f.size.pt:g} pt" if f.size else "",
                            "bold" if f.bold else "",
                            "italic" if f.italic else "",
                            "underline" if f.underline else "",
                            str(f.color.rgb) if f.color.rgb else "",
                        ],
                    )
                )
                if not styles or style != styles[-1]:
                    styles.append(style)
            self.add(
                p.text,
                loc,
                " · ".join(
                    filter(
                        None,
                        [
                            p.style.name if p.style else "",
                            str(p.alignment).split()[0]
                            if p.alignment is not None
                            else "",
                            *styles,
                        ],
                    )
                )[:500],
            )
            for rel in p._p.xpath(".//a:blip/@r:embed"):
                self.picture(doc.part.related_parts[rel].blob, loc)
        if doc._element.xpath(".//w:ins | .//w:del"):
            self.warnings.append(
                "Tracked edits may be omitted. Compare copies with changes accepted."
            )

    def read_pdf(self, data):
        with pdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise Invalid("Unlock the PDF first.")
            if len(doc) > 100:
                raise Invalid("Compare up to 100 PDF pages per file.")
            for page in doc:
                loc = f"Page {page.number + 1}"
                boxes = []
                if page.get_drawings():
                    try:
                        for j, t in enumerate(page.find_tables().tables, 1):
                            self.rows(t.extract(), f"{loc} · Table {j}")
                            boxes.append(pdf.Rect(t.bbox))
                    except Exception:  # noqa: BLE001 - preserve a fallback for unsupported media
                        self.warnings.append(loc + " · Table detection incomplete.")
                count = 0
                for i, b in enumerate(page.get_text("dict", sort=True)["blocks"], 1):
                    address = f"{loc} · Block {i}"
                    if b["type"] == 1:
                        self.picture(b["image"], address)
                        continue
                    spans = [
                        s
                        for l in b.get("lines", [])
                        for s in l["spans"]
                        if not any(
                            pdf.Rect(s["bbox"]).tl
                            + (pdf.Rect(s["bbox"]).br - pdf.Rect(s["bbox"]).tl) * 0.5
                            in box
                            for box in boxes
                        )
                    ]
                    if spans:
                        count += 1
                        style = " / ".join(
                            dict.fromkeys(
                                f"{s['font'].split('+')[-1]} {s['size']:.1f} pt #{s['color']:06x}"
                                for s in spans
                                if s["text"].strip()
                            )
                        )
                        self.add(
                            " ".join(s["text"] for s in spans), address, style[:500]
                        )
                if not count and not boxes:
                    self.warnings.append(loc + " · No selectable text. Scans need OCR.")

    def tex(self, source):
        if re.search(r"\\(?:input|include|bibliography|addbibresource)\b", source):
            self.warnings.append(
                "External LaTeX files are not loaded. Inline bibliography entries for full coverage."
            )
        source = re.sub(r"(?<!\\)%[^\n]*", "", source).replace(r"\%", "%")
        source = source.replace(r"\begin{document}", "\n\n").replace(
            r"\end{document}", "\n\n"
        )
        source = re.sub(
            r"\\(?:begin|end)\{(?:thebibliography|figure\*?|table\*?|document)\}(?:\{[^}]*\}|\[[^\]]*\])?",
            "\n\n",
            source,
        )
        chunks = re.split(
            r"(\\begin\{tabular\}.*?\\end\{tabular\}|\\(?:sub)*section\*?\{[^}]*\}|\\includegraphics(?:\[[^\]]*\])?\{[^}]*\}|\\caption\{[^}]*\})|\n\s*\n|(?=\\bibitem\b)",
            source,
            flags=re.DOTALL,
        )
        i = 0
        for c in chunks:
            if not c or not c.strip():
                continue
            c = c.strip()
            i += 1
            loc = f"Source block {i}"
            if c.startswith(r"\begin{tabular}"):
                body = re.sub(
                    r"\\begin\{tabular\}\s*\{[^}]*\}|\\end\{tabular\}|\\(?:hline|toprule|midrule|bottomrule)\b",
                    "",
                    c,
                )
                self.rows([r.split("&") for r in body.split(r"\\") if r.strip()], loc)
                continue
            kind = (
                "References"
                if c.startswith(r"\bibitem")
                else "Figures"
                if c.startswith((r"\includegraphics", r"\caption"))
                else "Text"
            )
            styles = re.findall(
                r"\\((?:sub)*section\*?|textbf|emph|textit|underline|large|small)\b", c
            )
            c = re.sub(
                r"\\(?:(?:sub)*section\*?|textbf|emph|textit|underline)\{([^{}]*)\}",
                r"\1",
                c,
            )
            self.add(c, loc, ", ".join(styles) or "Plain", kind)
