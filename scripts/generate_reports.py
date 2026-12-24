"""Create the Word reports from the Markdown sources.

    docs/SRS.md, docs/SDS.md, docs/STS.md  ->  reports/SRS.docx, SDS.docx, STS.docx

Team names come from docs/team.json. Page numbers in the table of contents are
taken from a trial layout made with LibreOffice. If LibreOffice is not installed,
Word is asked to fill in the table of contents when the file is opened.

Layout hints in the Markdown are HTML comments:
    <!-- table: caption | widths -->   <!-- figure: width in percent -->
    <!-- landscape -->                 <!-- portrait -->
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DOCS, REPORTS = ROOT / "docs", ROOT / "reports"
NAVY, TEAL, GREY = RGBColor(0x15, 0x27, 0x42), RGBColor(0x0E, 0x70, 0x68), RGBColor(0x56, 0x65, 0x7B)
STATUS = {"Pass": RGBColor(0x1B, 0x7A, 0x4B), "Fail": RGBColor(0xB4, 0x2A, 0x20),
          "Not Executed": RGBColor(0x8A, 0x5A, 0x00)}
FONT, MONO = "Calibri", "Courier New"
INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|<br>)")
HEADING = re.compile(r"(#{2,4}) (?:(\d+(?:\.\d+)*)\.? )?(.+)")


def element(tag: str, **attributes) -> OxmlElement:
    e = OxmlElement(tag)
    for name, value in attributes.items():
        e.set(qn(f"w:{name}"), str(value))
    return e


def shade(cell, colour: str) -> None:
    cell._tc.get_or_add_tcPr().append(element("w:shd", val="clear", color="auto", fill=colour))


class Report:
    def __init__(self, source: Path, pages: dict[str, int] | None):
        text = source.read_text(encoding="utf-8")
        _, front, body = text.split("---\n", 2)
        self.meta = dict(line.split(": ", 1) for line in front.strip().splitlines())
        self.lines = body.splitlines()
        self.team = json.loads((DOCS / "team.json").read_text(encoding="utf-8"))
        self.pages = pages
        self.doc = Document()
        self.tables = self.figures = self.bookmarks = 0
        self.width = 0.0            # text width of the current section, in cm
        self.dense = False          # smaller type in landscape tables
        self.toc = [(len(m[1]) - 1, (m[2] + "  " if m[2] else "") + self.plain(m[3]))
                    for m in map(HEADING.fullmatch, self.outside_code()) if m and len(m[1]) <= 3]
        self.styles()
        self.numbering()

    def outside_code(self):
        code = False
        for line in self.lines:
            if line.startswith("```"):
                code = not code
            elif not code:
                yield line

    @staticmethod
    def plain(text: str) -> str:
        return re.sub(r"[*`]|\[([^\]]+)\]\([^)]+\)", r"\1", text)

    # ------------------------------------------------------------- styles

    def styles(self) -> None:
        styles = self.doc.styles
        def font(style, size, bold=None, colour=None, name=FONT):
            style.font.name, style.font.size, style.font.bold = name, Pt(size), bold
            fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
            for kind in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(qn(f"w:{kind}"), None)
            for kind in ("ascii", "hAnsi", "eastAsia", "cs"):
                fonts.set(qn(f"w:{kind}"), name)
            if colour is not None:
                style.font.color.rgb = colour
        normal = styles["Normal"]
        font(normal, 11)
        normal.paragraph_format.space_after, normal.paragraph_format.line_spacing = Pt(7), 1.12
        for level, size, before, after in ((1, 18, 24, 8), (2, 13.5, 16, 5), (3, 11.5, 12, 4)):
            style = styles[f"Heading {level}"]
            font(style, size, True, NAVY if level < 3 else TEAL)
            style.paragraph_format.space_before = Pt(before)
            style.paragraph_format.space_after = Pt(after)
            style.paragraph_format.keep_with_next = True
        font(styles["Title"], 30, True, NAVY)
        border = styles["Title"].element.pPr.find(qn("w:pBdr"))
        if border is not None:
            styles["Title"].element.pPr.remove(border)
        font(styles["Caption"], 9.5, True, GREY)
        styles["Caption"].paragraph_format.space_after = Pt(4)
        for name, size in (("Header", 9), ("Footer", 9)):
            font(styles[name], size, None, GREY)
        code = styles.add_style("Code Block", WD_STYLE_TYPE.PARAGRAPH)
        code.base_style = normal
        font(code, 9, name=MONO)
        code.paragraph_format.space_after, code.paragraph_format.line_spacing = Pt(0), 1.0
        code.paragraph_format.left_indent = Cm(0.3)
        code.element.get_or_add_pPr().append(element("w:shd", val="clear", color="auto", fill="F1F4F8"))
        cell = styles.add_style("Table Text", WD_STYLE_TYPE.PARAGRAPH)
        cell.base_style = normal
        font(cell, 9.5)
        cell.paragraph_format.space_after, cell.paragraph_format.line_spacing = Pt(0), 1.0
        for level in (1, 2):
            toc = styles.add_style(f"TOC {level}", WD_STYLE_TYPE.PARAGRAPH)
            toc.base_style = normal
            font(toc, 10.5 if level == 1 else 9.5, level == 1, NAVY if level == 1 else None)
            toc.paragraph_format.space_after = Pt(1)
            toc.paragraph_format.line_spacing = 1.0
            toc.paragraph_format.space_before = Pt(3 if level == 1 else 0)
            toc.paragraph_format.left_indent = Cm(0 if level == 1 else 0.6)
            toc.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    def numbering(self) -> None:
        """Automatic section numbers, and one definition each for bullets and numbered lists."""
        self.num = self.doc.part.numbering_part.element
        def abstract(number, levels, multi="hybridMultilevel"):
            xml = "".join(
                f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>{style}'
                f'<w:suff w:val="tab"/><w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/>'
                f'<w:pPr><w:tabs><w:tab w:val="num" w:pos="{left}"/></w:tabs>'
                f'<w:ind w:left="{left}" w:hanging="{hang}"/></w:pPr></w:lvl>'
                for i, (fmt, text, left, hang, style) in enumerate(levels))
            node = parse_xml(f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{number}">'
                             f'<w:multiLevelType w:val="{multi}"/>{xml}</w:abstractNum>')
            self.num.insert(0, node)
        heads = [("decimal", ".".join(f"%{k}" for k in range(1, n + 1)), 567 + 113 * (n - 1),
                  567 + 113 * (n - 1), f'<w:pStyle w:val="Heading{n}"/>') for n in (1, 2, 3)]
        abstract(90, heads, "multilevel")
        abstract(91, [("bullet", "\u2022", 454, 284, "")])
        abstract(92, [("decimal", "%1.", 510, 340, "")])
        self.next_num = 900
        self.heading_num, self.bullet_num = self.new_num(90), self.new_num(91)
        for level in (1, 2, 3):
            ppr = self.doc.styles[f"Heading {level}"].element.get_or_add_pPr()
            node = element("w:numPr")
            node.append(element("w:ilvl", val=level - 1))
            node.append(element("w:numId", val=self.heading_num))
            ppr.insert_element_before(node, "w:spacing", "w:ind", "w:outlineLvl")

    def new_num(self, abstract: int, restart: bool = False) -> int:
        self.next_num += 1
        node = element("w:num", numId=self.next_num)
        node.append(element("w:abstractNumId", val=abstract))
        if restart:
            override = element("w:lvlOverride", ilvl=0)
            override.append(element("w:startOverride", val=1))
            node.append(override)
        self.num.append(node)
        return self.next_num

    @staticmethod
    def set_num(paragraph, num: int) -> None:
        ppr = paragraph._p.get_or_add_pPr()
        node = element("w:numPr")
        node.append(element("w:ilvl", val=0))
        node.append(element("w:numId", val=num))
        ppr.insert_element_before(node, "w:spacing", "w:ind", "w:jc", "w:rPr")

    # ------------------------------------------------------------- pieces

    @staticmethod
    def field(paragraph, code: str, shown: str = "1"):
        for kind, text in (("begin", None), (None, code), ("separate", None), ("shown", shown), ("end", None)):
            run = paragraph.add_run()
            if kind in ("begin", "separate", "end"):
                run._r.append(element("w:fldChar", fldCharType=kind))
            elif kind == "shown":
                run.text = text
            else:
                instruction = element("w:instrText")
                instruction.set(qn("xml:space"), "preserve")
                instruction.text = f" {text} "
                run._r.append(instruction)

    def inline(self, paragraph, text: str, size: float | None = None, bold: bool = False) -> None:
        for part in INLINE.split(text):
            if not part:
                continue
            if part == "<br>":
                paragraph.add_run().add_break()
                continue
            if part.startswith("**"):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
            elif part.startswith("`"):
                run = paragraph.add_run(part[1:-1])
                run.font.name = MONO
                run._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), MONO)
                run.font.size = Pt((size or 11) - 1)
                continue
            elif part.startswith("[") and "](" in part:
                run = paragraph.add_run(part[1:part.index("](")])
            else:
                run = paragraph.add_run(part)
            if size:
                run.font.size = Pt(size)
            if bold:
                run.bold = True

    def caption(self, kind: str, number: int, text: str):
        p = self.doc.add_paragraph(style="Caption")
        p.add_run(f"{kind} ")
        self.field(p, f"SEQ {kind} \\* ARABIC", str(number))
        p.add_run(f". {text}")
        return p

    def heading(self, match) -> None:
        level, number, text = len(match[1]) - 1, match[2], self.plain(match[3])
        p = self.doc.add_paragraph(style=f"Heading {level}")
        if not number:
            self.set_num(p, 0)
            p.paragraph_format.left_indent = p.paragraph_format.first_line_indent = Cm(0)
        self.bookmarks += 1
        p._p.append(element("w:bookmarkStart", id=self.bookmarks, name=f"_Toc{self.bookmarks:05}"))
        p.add_run(text)
        p._p.append(element("w:bookmarkEnd", id=self.bookmarks))

    def picture(self, path: Path, caption: str, percent: float) -> None:
        width, height = Image.open(path).size
        shown = min(self.width * percent / 100, 20.0 * width / height)   # at most 20 cm high
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(6), Pt(3)
        run = p.add_run()
        run.add_picture(str(path), width=Cm(shown))
        run._r.find(".//" + qn("wp:docPr")).set("descr", caption)
        self.figures += 1
        c = self.caption("Figure", self.figures, caption)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_after = Pt(12)

    def table(self, rows: list[list[str]], caption: str, widths: list[float]) -> None:
        self.tables += 1
        self.caption("Table", self.tables, caption).paragraph_format.keep_with_next = True
        self.grid(rows, widths, 8 if self.dense else 9.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def grid(self, rows: list[list[str]], widths: list[float], size: float):
        t = self.doc.add_table(rows=0, cols=len(widths))
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        properties = t._tbl.tblPr
        properties.append(parse_xml(
            f'<w:tblBorders {nsdecls("w")}>' + "".join(
                f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="C6D0DC"/>'
                for side in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>"))
        properties.append(parse_xml(
            f'<w:tblCellMar {nsdecls("w")}><w:top w:w="55" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
            '<w:bottom w:w="55" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'))
        total = sum(widths)
        cm = [self.width * w / total for w in widths]
        for column, w in zip(t.columns, cm):
            column.width = Cm(w)
        short = len(rows) <= 9 and not self.dense      # keep a short table on one page
        for n, values in enumerate(rows):
            row = t.add_row()
            row._tr.get_or_add_trPr().append(element("w:cantSplit"))
            if n == 0:
                row._tr.get_or_add_trPr().append(element("w:tblHeader"))
            for cell, value, w in zip(row.cells, values, cm):
                cell.width = Cm(w)
                p = cell.paragraphs[0]
                p.style = "Table Text"
                if n == 0:
                    shade(cell, "152742")
                    self.inline(p, value, size, True)
                    for run in p.runs:
                        run.font.color.rgb = RGBColor(255, 255, 255)
                    p.paragraph_format.keep_with_next = True
                else:
                    self.inline(p, value, size)
                    if value in STATUS:
                        p.runs[0].bold, p.runs[0].font.color.rgb = True, STATUS[value]
                    if n % 2 == 0:
                        shade(cell, "F5F8FB")
                    p.paragraph_format.keep_with_next = short and n < len(rows) - 1
        return t

    # ------------------------------------------------------------- pages

    def section(self, landscape: bool, first: bool = False):
        s = self.doc.sections[0]
        if not first:
            last = self.doc.paragraphs[-1]
            if not last.text and last._p.getnext() is self.doc.element.body.sectPr \
                    and not last._p.findall(".//" + qn("w:drawing")):
                last._p.getparent().remove(last._p)      # the space after a table is not needed here
            s = self.doc.add_section(WD_SECTION.NEW_PAGE)
            for p in self.doc.element.body.iterchildren(qn("w:p")):
                if p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None:
                    end = p                              # the paragraph that carries the section break
            fmt = Paragraph(end, self.doc).paragraph_format
            fmt.space_after, fmt.line_spacing = Pt(0), Pt(1)
        s.different_first_page_header_footer = False
        s.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
        s.page_width, s.page_height = (Cm(29.7), Cm(21)) if landscape else (Cm(21), Cm(29.7))
        s.left_margin = s.right_margin = Cm(1.8 if landscape else 2.5)
        s.top_margin, s.bottom_margin = Cm(2.4), Cm(2.0)
        s.header_distance = s.footer_distance = Cm(1.0)
        self.width, self.dense = (26.1, True) if landscape else (16.0, False)
        return s

    def running_heads(self, s) -> None:
        s.header.is_linked_to_previous = s.footer.is_linked_to_previous = False
        for part, left, right in ((s.header, "StudyFlow: Academic Workload Planner", self.meta["title"]),
                                  (s.footer, "CSC3109, SZABIST University, Larkana Campus", None)):
            p = part.paragraphs[0]
            stops = p.paragraph_format.tab_stops
            stops.add_tab_stop(Cm(self.width), WD_TAB_ALIGNMENT.RIGHT)
            ppr = p._p.get_or_add_pPr()
            for old in (4680, 9360):       # the default stops of the Header and Footer styles
                ppr.find(qn("w:tabs")).insert(0, element("w:tab", val="clear", pos=old))
            p.add_run(left + "\t" + (right or "Page "))
            if right is None:
                self.field(p, "PAGE")
                p.add_run(" of ")
                self.field(p, "NUMPAGES")

    def title_page(self) -> None:
        d = self.doc
        def line(text, size, bold=False, colour=None, before=0, after=4, style=None):
            p = d.add_paragraph(style=style)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
            run = p.add_run(text)
            run.font.size, run.bold = Pt(size), bold
            if colour is not None:
                run.font.color.rgb = colour
        line("SZABIST University, Larkana Campus", 18, True, NAVY, before=10)
        line("Department of Computer Science", 13, colour=GREY)
        line("CSC3109 Introduction to Software Engineering", 13, colour=GREY, after=44)
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(ROOT / "assets" / "icon.png"), width=Cm(2.6))
        p._p.find(".//" + qn("wp:docPr")).set("descr", "StudyFlow logo")
        line("StudyFlow", 34, True, NAVY, before=8, after=0)
        line("Multi-User Academic Workload Planning Application", 14, colour=GREY, after=34)
        line(self.meta["title"], 24, True, TEAL, after=4)
        line(f"Version {self.meta['version']}, December 2026", 11, colour=GREY, after=40)
        line("Submitted by", 12, True, NAVY, after=6)
        self.grid([["Name", "Registration number", "GitHub username"]]
                  + [[m["name"], m["registration"], m["github"]] for m in self.team["members"]],
                  [38, 31, 31], 11)
        line("Submitted to", 12, True, NAVY, before=26, after=2)
        line("Abdul Muqtadar, Instructor", 12)

    def contents(self) -> None:
        p = self.doc.add_paragraph()
        p.paragraph_format.page_break_before = True
        p.paragraph_format.space_after = Pt(8)
        run = p.add_run("Contents")
        run.bold, run.font.size, run.font.color.rgb = True, Pt(18), NAVY
        for n, (level, text) in enumerate(self.toc):
            p = self.doc.add_paragraph(style=f"TOC {level}")
            if n == 0:
                run = p.add_run()
                run._r.append(element("w:fldChar", fldCharType="begin"))
                run = p.add_run()
                instruction = element("w:instrText")
                instruction.set(qn("xml:space"), "preserve")
                instruction.text = ' TOC \\o "1-2" \\h \\z \\u '
                run._r.append(instruction)
                p.add_run()._r.append(element("w:fldChar", fldCharType="separate"))
            link = element("w:hyperlink", anchor=f"_Toc{self.toc_target(n):05}", history=1)
            run = p.add_run(text + (f"\t{self.pages[text]}" if self.pages and text in self.pages else ""))
            link.append(run._r)
            p._p.append(link)
            if n == len(self.toc) - 1:
                p.add_run()._r.append(element("w:fldChar", fldCharType="end"))
        if not self.pages:
            self.doc.settings.element.append(element("w:updateFields", val="true"))

    def toc_target(self, index: int) -> int:
        """Bookmarks are numbered over all headings, the contents show only two levels."""
        if not hasattr(self, "_targets"):
            heads = [m for m in map(HEADING.fullmatch, self.outside_code()) if m]
            self._targets = [n for n, m in enumerate(heads, 1) if len(m[1]) <= 3]
        return self._targets[index]

    # ------------------------------------------------------------- body

    def body(self) -> None:
        lines, i, hint, percent = self.lines, 0, None, 100.0
        number_list = None
        while i < len(lines):
            line = lines[i]
            if not re.match(r"\d+\. ", line):
                number_list = None if line.strip() else number_list
            if m := re.fullmatch(r"<!-- (\w+)(?:: (.*?))? -->", line):
                if m[1] == "table":
                    caption, widths = m[2].rsplit(" | ", 1)
                    hint = caption, [float(w) for w in widths.split(",")]
                elif m[1] == "figure":
                    percent = float(m[2])
                else:
                    self.running_heads(self.section(m[1] == "landscape"))
            elif m := HEADING.fullmatch(line):
                self.heading(m)
            elif line.startswith("```"):
                end = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("```"))
                block, i = lines[i + 1:end], end
                if line == "```mermaid":
                    name, caption = re.fullmatch(r"%% name: ([\w-]+) \| (.*)", block[0]).groups()
                    self.picture(DOCS / "diagrams" / f"{name}.png", caption, percent)
                    percent = 100.0
                else:
                    for n, text in enumerate(block):
                        p = self.doc.add_paragraph(text, style="Code Block")
                        p.paragraph_format.keep_with_next = n < len(block) - 1
                    p.paragraph_format.space_after = Pt(9)
            elif m := re.fullmatch(r"!\[(.*)\]\((.*)\)", line):
                self.picture(DOCS / m[2], m[1], percent)
                percent = 100.0
            elif line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"):
                    rows.append([c.strip().replace("\\|", "|")
                                 for c in re.split(r"(?<!\\)\|", lines[i])[1:-1]])
                    i += 1
                i -= 1
                del rows[1]                                     # the |---| line
                if hint is None:
                    raise SystemExit(f"Table without a caption: {rows[0]}")
                self.table(rows, *hint)
                hint = None
            elif m := re.match(r"(- |\d+\. )(.*)", line):
                p = self.doc.add_paragraph()
                p.paragraph_format.space_after = Pt(3)
                if m[1] == "- ":
                    self.set_num(p, self.bullet_num)
                else:
                    number_list = number_list or self.new_num(92, True)
                    self.set_num(p, number_list)
                self.inline(p, m[2])
                if i + 1 >= len(lines) or not lines[i + 1].strip():
                    p.paragraph_format.space_after = Pt(9)
            elif line.strip():
                p = self.doc.add_paragraph()
                self.inline(p, line)
                following = next((x for x in lines[i + 1:] if x.strip()), "")
                p.paragraph_format.keep_with_next = following.startswith(("<!-- table", "<!-- figure"))
            i += 1

    def build(self, target: Path) -> None:
        first = self.section(False, first=True)
        self.title_page()
        self.contents()
        self.running_heads(first)
        first.different_first_page_header_footer = True
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        self.body()
        core = self.doc.core_properties
        core.title = f"StudyFlow: {self.meta['title']}"
        core.subject, core.author = "CSC3109 semester project", "StudyFlow project team"
        core.comments = ""
        target.parent.mkdir(exist_ok=True)
        self.doc.save(target)


def find_pages(docx: Path, toc: list[tuple[int, str]]) -> dict[str, int] | None:
    """Lay the document out once and look up the page of each heading."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office or not shutil.which("pdftotext"):
        return None
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([office, f"-env:UserInstallation=file://{folder}/profile", "--headless",
                        "--convert-to", "pdf", "--outdir", folder, str(docx)],
                       check=True, capture_output=True, timeout=120)
        text = subprocess.run(["pdftotext", "-layout", f"{folder}/{docx.stem}.pdf", "-"],
                              check=True, capture_output=True, text=True).stdout
    squeeze = lambda s: re.sub(r"\W+", "", s)                                          # noqa: E731
    pages = [[squeeze(line) for line in page.splitlines()] for page in text.split("\f")]
    found, page = {}, next(n for n, lines in enumerate(pages) if n > 1 and squeeze(toc[0][1]) in lines)
    for _, title in toc:
        page = next((n for n in range(page, len(pages)) if squeeze(title) in pages[n]), None)
        if page is None:
            print(f"  page not found: {title}")
            return None
        found[title] = page + 1
    return found


def main() -> None:
    for name in sys.argv[1:] or ("SRS", "SDS", "STS"):
        source, target = DOCS / f"{name}.md", REPORTS / f"{name}.docx"
        draft = Report(source, {"": 0})
        draft.build(target)
        pages = find_pages(target, draft.toc)
        Report(source, pages).build(target)
        print(f"{target.relative_to(ROOT)}: {draft.tables} tables, {draft.figures} figures"
              + ("" if pages else ", contents will be filled in by Word"))


if __name__ == "__main__":
    main()
