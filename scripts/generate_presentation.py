"""Create reports/Project_Presentation.pptx.

The test figures are read from docs/evidence and the team from docs/team.json, so
running the script again after a new test run or a GitHub Actions run updates them.
Shapes, tables and charts can be edited in PowerPoint. The talk is in the notes.
"""
import json
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from generate_sts import read_pytest
from test_cases import GROUPS

ROOT = Path(__file__).resolve().parent.parent
SHOTS, DIAGRAMS, EVIDENCE = (ROOT / "docs" / d for d in ("screenshots", "diagrams", "evidence"))
COLOURS = {"dk1": "17212F", "lt1": "FFFFFF", "dk2": "152642", "lt2": "EEF3F7", "accent1": "0E8074",
           "accent2": "C98A12", "accent3": "B8362B", "accent4": "5B6B80", "accent5": "7FD1C4",
           "accent6": "C6D3E0", "hlink": "0E7068", "folHlink": "5B6B80"}
INK, WHITE, NAVY, PALE, TEAL, AMBER, RED, GREY, MINT, LINE = (
    RGBColor.from_string(COLOURS[k]) for k in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2",
                                               "accent3", "accent4", "accent5", "accent6"))
BOX, ROUND, OVAL = MSO_SHAPE.RECTANGLE, MSO_SHAPE.ROUNDED_RECTANGLE, MSO_SHAPE.OVAL
LEFT, TOP, WIDTH = 0.6, 1.55, 12.13          # content area in inches


def new_deck():
    """The default template with our own theme colours, fonts and title position."""
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    master = deck.slide_master
    theme = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
    root = etree.fromstring(theme.blob)
    a = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    root.set("name", "StudyFlow")
    for name, value in COLOURS.items():
        node = root.find(f".//a:clrScheme/a:{name}", a)
        node[:] = [etree.SubElement(node, qn("a:srgbClr"), val=value)]
    for kind, font in (("major", "Cambria"), ("minor", "Calibri")):
        root.find(f".//a:{kind}Font/a:latin", a).set("typeface", font)
    theme._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    keep = deck.slide_layouts.get_by_name("Title Only")
    for layout in list(deck.slide_layouts):
        if layout is not keep:
            deck.slide_layouts.remove(layout)
    for holder in (master, keep):
        for shape in list(holder.placeholders):
            kind = shape.placeholder_format.type
            if kind == 1:                                    # title
                shape.left, shape.top = Inches(LEFT), Inches(0.5)
                shape.width, shape.height = Inches(WIDTH), Inches(0.8)
                body = shape.text_frame._txBody.bodyPr
                for side in ("lIns", "tIns", "rIns", "bIns"):
                    body.set(side, "0")
                body.set("anchor", "ctr")
            elif kind == 13:                                 # slide number
                shape.left, shape.top = Inches(11.73), Inches(6.95)
                shape.width, shape.height = Inches(1), Inches(0.3)
            elif holder is keep:
                shape._element.getparent().remove(shape._element)
            else:
                shape.left, shape.top = Inches(LEFT), Inches(TOP)
                shape.width, shape.height = Inches(6), Inches(5)
    title = master._element.find(".//" + qn("p:titleStyle") + "/" + qn("a:lvl1pPr"))
    title.set("algn", "l")
    run = title.find(qn("a:defRPr"))
    run.set("sz", "3600")
    run.set("b", "1")
    run.find(".//" + qn("a:schemeClr")).set("val", "tx2")
    return deck, keep


class Slide:
    def __init__(self, deck, layout, title: str, notes: str, dark: bool = False):
        self.s = deck.slides.add_slide(layout)
        self.s.shapes.title.text = title
        self.s.notes_slide.notes_text_frame.text = notes
        if dark:
            self.s.background.fill.solid()
            self.s.background.fill.fore_color.rgb = NAVY
            self.s.shapes.title.text_frame.paragraphs[0].runs[0].font.color.rgb = WHITE
        else:
            for ph in layout.placeholders:
                if ph.placeholder_format.type == 13:
                    copy = etree.fromstring(etree.tostring(ph._element))
                    self.s.shapes._spTree.append(copy)

    def text(self, x, y, w, h, lines, size=16, colour=INK, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, gap=0.0, bullet=False):
        """Lines are strings, or lists of (text, bold, colour) for mixed runs."""
        shape = self.s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        self.write(shape, lines, size, colour, bold, align, anchor, gap, bullet)
        return shape

    @staticmethod
    def write(shape, lines, size, colour, bold=False, align=PP_ALIGN.LEFT,
              anchor=MSO_ANCHOR.TOP, gap=0.0, bullet=False, margin=0.0):
        frame = shape.text_frame
        frame.word_wrap, frame.vertical_anchor = True, anchor
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Inches(margin)
        for n, line in enumerate([lines] if isinstance(lines, str) else lines):
            p = frame.paragraphs[0] if n == 0 else frame.add_paragraph()
            p.alignment = align
            p.space_after = Pt(gap)
            if bullet:
                ppr = p._p.get_or_add_pPr()
                ppr.set("marL", "228600")
                ppr.set("indent", "-228600")
                etree.SubElement(ppr, qn("a:buFont"), typeface="Arial")
                etree.SubElement(ppr, qn("a:buChar"), char="\u2022")
            for part in ([(line, bold, None)] if isinstance(line, str) else line):
                run = p.add_run()
                run.text = part[0]
                run.font.size, run.font.bold = Pt(size), part[1]
                run.font.color.rgb = part[2] if part[2] is not None else colour

    def shape(self, kind, x, y, w, h, fill=PALE, text=None, size=16, colour=INK, bold=False,
              align=PP_ALIGN.CENTER, outline=None):
        s = self.s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
        s.shadow.inherit = False
        s.fill.solid()
        s.fill.fore_color.rgb = fill
        if outline is None:
            s.line.fill.background()
        else:
            s.line.color.rgb, s.line.width = outline, Pt(1)
        if kind == ROUND:
            s.adjustments[0] = min(0.09 / min(w, h), 0.5)
        if text is not None:
            self.write(s, text, size, colour, bold, align, MSO_ANCHOR.MIDDLE, margin=0.1)
        return s

    def arrow(self, x1, y1, x2, y2, colour=GREY):
        c = self.s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Inches(v) for v in (x1, y1, x2, y2)))
        c.line.color.rgb, c.line.width = colour, Pt(1.75)
        c.line._get_or_add_ln().append(etree.fromstring(
            '<a:tailEnd xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" type="triangle"/>'))

    def picture(self, path, x, y, w=None, h=None, alt="", crop=(0, 0, 0, 0), border=True):
        p = self.s.shapes.add_picture(str(path), Inches(x), Inches(y))
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
        width, height = Image.open(path).size
        ratio = width * (1 - crop[0] - crop[2]) / (height * (1 - crop[1] - crop[3]))
        w = w or h * ratio
        p.width, p.height = Inches(w), Inches(w / ratio)
        if border:
            p.line.color.rgb, p.line.width = LINE, Pt(1)
        p._element.nvPicPr.cNvPr.set("descr", alt)
        return w, w / ratio

    def table(self, x, y, widths, rows, size=14, height=0.42):
        t = self.s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y),
                                    Inches(sum(widths)), Inches(height * len(rows))).table
        t.horz_banding = False
        for column, w in zip(t.columns, widths):
            column.width = Inches(w)
        for r, values in enumerate(rows):
            t.rows[r].height = Inches(height)
            for cell, value in zip(t.rows[r].cells, values):
                cell.fill.solid()
                cell.fill.fore_color.rgb = NAVY if r == 0 else PALE if r % 2 == 0 else WHITE
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                run = cell.text_frame.paragraphs[0].add_run()
                run.text = str(value)
                run.font.size, run.font.bold = Pt(size), r == 0
                run.font.color.rgb = WHITE if r == 0 else INK

    def bars(self, x, y, w, h, names, values, title, number="0"):
        data = CategoryChartData()
        data.categories = names
        data.add_series(title, values)
        chart = self.s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y),
                                        Inches(w), Inches(h), data).chart
        chart.has_legend = False
        chart.has_title = True
        chart.chart_title.text_frame.text = title
        font = chart.chart_title.text_frame.paragraphs[0].runs[0].font
        font.size, font.bold, font.color.rgb = Pt(14), True, NAVY
        chart.font.size, chart.font.color.rgb = Pt(12), INK
        plot = chart.plots[0]
        plot.gap_width = 45
        plot.has_data_labels = True
        plot.data_labels.number_format, plot.data_labels.number_format_is_linked = number, False
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        plot.series[0].format.fill.solid()
        plot.series[0].format.fill.fore_color.rgb = TEAL
        chart.category_axis.reverse_order = True
        chart.category_axis.format.line.color.rgb = LINE
        chart.category_axis.has_major_gridlines = False
        chart.value_axis.visible = chart.value_axis.has_major_gridlines = False
        chart.value_axis.minimum_scale = 0


def main() -> None:
    deck, layout = new_deck()
    def slide(title, notes, dark=False):
        return Slide(deck, layout, title, notes, dark)
    team = json.loads((ROOT / "docs" / "team.json").read_text(encoding="utf-8"))
    totals, results = read_pytest()
    browser = json.loads((EVIDENCE / "browser_results.json").read_text(encoding="utf-8"))["results"]
    other = json.loads((EVIDENCE / "other_results.json").read_text(encoding="utf-8"))
    browser_passed = sum(r["status"] == "Pass" for r in browser)

    # 1 ------------------------------------------------------------------ title
    s = slide("StudyFlow", "Introduce the team and the project in one sentence: StudyFlow is a planner that "
              "tells a student what to study first, whether the workload is realistic and when to do it.", True)
    title = s.s.shapes.title
    title.left, title.top, title.width, title.height = (Inches(v) for v in (LEFT, 1.75, 5.4, 0.95))
    title.text_frame.paragraphs[0].runs[0].font.size = Pt(54)
    s.picture(ROOT / "assets" / "icon.png", LEFT, 0.75, h=0.85, alt="StudyFlow logo", border=False)
    s.text(LEFT, 2.8, 5.2, 0.9, "Multi-User Academic Workload Planning Application", 20, MINT)
    s.text(LEFT, 3.95, 5.2, 1.1, ["CSC3109 Introduction to Software Engineering",
                                 "Department of Computer Science", "SZABIST University, Larkana Campus",
                                 "Instructor: Abdul Muqtadar"], 14, WHITE, gap=2)
    s.text(LEFT, 5.45, 5.2, 1.2, [f"{m['name']}, {m['registration']}" for m in team["members"]], 14, MINT, gap=2)
    s.picture(SHOTS / "03_dashboard.png", 6.2, 1.45, w=6.55, alt="StudyFlow dashboard")

    # 2 ----------------------------------------------------------- introduction
    s = slide("One place to plan a semester", "Explain the idea before any technical detail. The student enters "
              "simple facts. Everything on the right is calculated by StudyFlow.")
    s.shape(ROUND, LEFT, TOP, 3.7, 4.9)
    s.text(LEFT + .3, TOP + .3, 3.1, .4, "The student enters", 20, NAVY, True)
    s.text(LEFT + .3, TOP + .95, 3.1, 3.7, ["Courses", "Tasks and deadlines", "Importance from 1 to 5",
                                          "Estimated effort", "Prerequisites", "Study hours for each weekday"],
           16, gap=9, bullet=True)
    s.arrow(4.4, 4.0, 5.0, 4.0, TEAL)
    for n, (head, what) in enumerate((("Priority", "What to do first, with a score from 0 to 100"),
                                      ("Workload", "Planned hours compared with study hours"),
                                      ("Conflicts", "Problems explained before they happen"),
                                      ("Schedule", "A daily plan that respects every deadline"),
                                      ("Progress", "Completed and remaining work per course"),
                                      ("Privacy", "Each student sees only their own data"))):
        x, y = 5.1 + 3.9 * (n % 2), TOP + 1.7 * (n // 2)
        s.shape(ROUND, x, y, 3.73, 1.5, NAVY if n % 2 == n // 2 % 2 else TEAL)
        s.text(x + .25, y + .2, 3.2, .4, head, 20, WHITE, True)
        s.text(x + .25, y + .7, 3.25, .7, what, 15, WHITE)

    # 3 ---------------------------------------------------------------- problem
    s = slide("A task list does not answer the hard questions",
              "Use an example the class knows: three deadlines in one week. A list shows the dates but not "
              "that the hours do not fit.")
    for n, (question, why) in enumerate((
            ("What should I work on first?", "The nearest deadline is not always right. A small quiz tomorrow "
             "can matter less than a large project due in four days."),
            ("Is my workload realistic?", "A list does not add up the hours or compare them with the time a "
             "student has."),
            ("Where are the problems?", "Deadlines that fall together, or a project that depends on unfinished "
             "work, are often noticed too late."))):
        y = TOP + 1.68 * n
        s.shape(OVAL, LEFT, y + .2, .95, .95, TEAL, "?", 32, WHITE, True)
        s.text(LEFT + 1.35, y + .08, 10.4, .5, question, 24, NAVY, True)
        s.text(LEFT + 1.35, y + .62, 9.6, .8, why, 17)

    # 4 ------------------------------------------------------------- objectives
    s = slide("Six objectives guided the work", "Say that each objective can be checked. The later slides show "
              "the evidence for each one.")
    for n, (head, what) in enumerate((
            ("Prioritise", "Rank tasks with a formula that can be checked by hand"),
            ("Warn", "Detect overload, clashes and impossible deadlines early"),
            ("Plan", "Suggest a daily schedule within the student's own hours"),
            ("Protect", "Hash passwords, validate tokens and isolate every account"),
            ("Prove", "Trace every requirement to a design section and to tests"),
            ("Repeat", "Run the same tests on every change with GitHub Actions"))):
        x, y = LEFT + 4.13 * (n % 3), TOP + 2.5 * (n // 3)
        s.shape(ROUND, x, y, 3.87, 2.25)
        s.text(x + .3, y + .3, 3.3, .5, head, 24, TEAL, True)
        s.text(x + .3, y + .95, 3.3, 1.1, what, 17)

    # 5 -------------------------------------------------------------- scope
    s = slide("Scope and limitations", "Be open about the limits. They are choices for a local course project "
              "and are listed in the SRS.")
    for x, fill, head, colour, items, ink in (
            (LEFT, TEAL, "In scope", WHITE, ["Several students on one installation", "Courses, tasks and prerequisites",
             "Priority, workload, conflicts, schedule and analytics", "Local use with an SQLite database",
             "Automated tests and a CI workflow"], WHITE),
            (LEFT + 4.13, PALE, "Out of scope", NAVY, ["Cloud hosting and deployment", "Mobile application",
             "Artificial intelligence", "Login through other services"], INK),
            (LEFT + 8.26, PALE, "Known limitations", NAVY, ["No password reset, because there is no email service",
             "Reloading the browser page ends the session", "The same study hours every week",
             "The schedule follows a rule and is not always the best possible"], INK)):
        s.shape(ROUND, x, TOP, 3.87, 4.9, fill)
        s.text(x + .3, TOP + .3, 3.3, .5, head, 22, colour, True)
        s.text(x + .3, TOP + 1.0, 3.3, 3.7, items, 16, ink, gap=9, bullet=True)

    # 6 --------------------------------------------------- functional requirements
    s = slide("Eleven functional requirements", "FR-01 to FR-11 use the numbers of the course brief, so the "
              "SRS, SDS and STS can be read side by side.")
    for n, (name, what) in enumerate((
            ("Tasks and courses", "Create, view, change, delete"), ("Smart priority", "Score and level"),
            ("Workload analysis", "Day, week or date range"), ("Conflict detection", "Four kinds of problem"),
            ("Study schedule", "Daily plan with reasons"), ("Dependencies", "Prerequisites, no circles"),
            ("Progress analytics", "Per course and overall"), ("Registration, login", "bcrypt password hash"),
            ("JWT authentication", "Valid for one hour"), ("Streamlit pages", "Eight separate pages"),
            ("Logout", "Clears the session"))):
        x, y = LEFT + 3.09 * (n % 4), TOP + 1.7 * (n // 4)
        s.shape(ROUND, x, y, 2.86, 1.5)
        s.text(x + .2, y + .16, 2.5, .3, f"FR-{n + 1:02}", 12, TEAL, True)
        s.text(x + .2, y + .47, 2.6, .4, name, 18, NAVY, True)
        s.text(x + .2, y + .92, 2.6, .4, what, 14)

    # 7 -------------------------------------------------------- technology stack
    s = slide("Technology stack", "The stack was given in the brief. Explain what each part does, not only its name.")
    s.table(LEFT, TOP, [2.9, 3.6, 5.63], [
        ["Technology", "Used for", "Why it fits"],
        ["Python 3.11 or newer", "All program code", "One language for interface, rules and tests"],
        ["Streamlit", "Eight pages and forms", "A local web interface without separate HTML or JavaScript"],
        ["Plotly", "Workload and progress charts", "Interactive charts that work inside Streamlit"],
        ["SQLite", "Data storage", "One file, no server to install, real foreign keys"],
        ["bcrypt", "Password hashing", "Slow by design, with a separate salt for each password"],
        ["PyJWT", "Login tokens", "A signature shows any change to the token"],
        ["pytest", "Automated tests", "Short tests and temporary databases"],
        ["GitHub Actions", "Continuous integration", "Runs the tests after each push and pull request"],
        ["python-dotenv", "Settings", "Keeps the secret in .env and out of the code"]], 15, 0.49)

    # 8 ------------------------------------------------------------ architecture
    s = slide("Layered architecture", "Follow one click from top to bottom. Pages contain no SQL. The service "
              "receives the token and not a user ID, so a page cannot ask for another user's data.")
    layers = (("Presentation", "app.py, pages/, src/ui/", "Shows pages, reads forms, shows errors", TEAL, WHITE),
              ("Authentication and authorization", "src/auth/", "Checks the token, the user and the permission", NAVY, WHITE),
              ("Application services", "src/services/", "Priority, workload, conflicts, dependencies, schedule", NAVY, WHITE),
              ("Data access", "src/repositories/", "All SQL, always filtered by the owner", TEAL, WHITE),
              ("Database", "study_planner.db", "Tables, keys and checks in SQLite", PALE, INK))
    for n, (name, where, job, fill, ink) in enumerate(layers):
        y = TOP + 1.03 * n
        s.shape(ROUND, LEFT, y, 8.0, .78, fill)
        s.text(LEFT + .25, y, 3.2, .78, name, 17, ink, True, anchor=MSO_ANCHOR.MIDDLE)
        s.text(LEFT + 3.45, y, 4.4, .78, job, 15, ink, anchor=MSO_ANCHOR.MIDDLE)
        s.text(LEFT + 8.3, y, 3.8, .78, where, 15, GREY, anchor=MSO_ANCHOR.MIDDLE)
        if n:
            s.arrow(LEFT + 4, y - .25, LEFT + 4, y)

    # 9 ---------------------------------------------------------------- database
    s = slide("Database with ownership built in", "Point at user_id in each table. The foreign key uses the "
              "course ID and the user ID together, so SQLite itself refuses a task in another user's course.")
    _, h = s.picture(DIAGRAMS / "er.png", LEFT, TOP - .1, w=12.13, alt="Entity-relationship diagram with six tables")
    y = TOP + h + .08
    s.text(LEFT, y, 12.1, .5, [[("Six tables. ", True, NAVY), ("Every row has an owner, and keys that include "
           "user_id stop links between two accounts.", False, None)]], 15)

    # 10 --------------------------------------------------------- authentication
    s = slide("Login, tokens and data isolation", "Stress that hiding a page is only for comfort. The check "
              "happens again in every service function. A missing and a foreign record give the same message.")
    steps = (("Password", "Compared with the bcrypt hash"), ("Token", "Signed JWT, valid for one hour"),
             ("Validation", "Signature, expiry, claims, user and role"), ("Permission", "May this role do this?"),
             ("Ownership", "WHERE id = ? AND user_id = ?"))
    for n, (head, what) in enumerate(steps):
        x = LEFT + 2.49 * n
        s.shape(ROUND, x, TOP, 2.17, 1.95, TEAL if n < 2 else NAVY)
        s.text(x + .18, TOP + .22, 1.9, .4, head, 18, WHITE, True)
        s.text(x + .18, TOP + .75, 1.85, 1.1, what, 15, WHITE)
        if n:
            s.arrow(x - .3, TOP + .98, x - .03, TOP + .98)
    s.text(LEFT, TOP + 2.03, 4.7, .3, "Once at login", 14, GREY)
    s.text(LEFT + 4.98, TOP + 2.03, 7, .3, "At every protected operation", 14, GREY)
    s.table(LEFT, TOP + 2.6, [4.4, 7.73], [
        ["If someone tries to", "StudyFlow answers"],
        ["use a changed, expired or unsigned token", "The session is cleared and the login page opens"],
        ["open another student's task", "\u201cTask not found.\u201d, the same as for a task that does not exist"],
        ["guess which emails have accounts", "One message for an unknown email and for a wrong password"]], 15, 0.55)

    # 11 --------------------------------------------------------------- priority
    s = slide("Priority score that can be checked by hand", "Work through the example: 45 plus 35 plus 6.75 is "
              "86.75, which is Critical. Weights are design decisions, explained in the SDS.")
    s.shape(ROUND, LEFT, TOP, 12.13, .95, NAVY, "Priority = 0.50 \u00d7 urgency + 0.35 \u00d7 importance + 0.15 \u00d7 effort",
            24, WHITE, True)
    s.table(LEFT, TOP + 1.3, [1.6, 4.4], [
        ["Factor", "From 0 to 100"], ["Urgency", "100 when due today, 0 from 30 days on"],
        ["Importance", "Level 1 gives 0, level 5 gives 100"], ["Effort", "Full points from 20 hours"]], 15, .5)
    for n, (level, limit, fill) in enumerate((("Critical", "75 or more", RED), ("High", "55 or more", AMBER),
                                              ("Medium", "35 or more", TEAL), ("Low", "below 35", GREY))):
        s.shape(ROUND, LEFT + 1.52 * n, TOP + 3.75, 1.4, 1.0, fill if n != 1 else RGBColor(0x8F, 0x5E, 0x06),
                [level, limit], 15, WHITE, True)
    s.bars(7.1, TOP + 1.2, 5.63, 3.7, ["Urgency", "Importance", "Effort"], [45, 35, 6.75],
           "Due in 3 days, importance 5, 9 hours: 86.75 points", "0.##")

    # 12 --------------------------------------------------------------- workload
    s = slide("Workload and conflicts", "The remaining effort is spread over the days until the deadline. Red "
              "means more planned hours than study hours, amber means at least 80 percent.")
    s.picture(SHOTS / "08_workload.png", LEFT, TOP, w=7.55, alt="Workload page with planned hours and study hours")
    s.text(8.5, TOP, 4.2, .4, "Load of each day", 20, NAVY, True)
    for n, (colour, label) in enumerate(((RED, "Overloaded: more than the study hours"),
                                         (AMBER, "Approaching capacity: 80% or more"),
                                         (TEAL, "Safe: below 80%"))):
        s.shape(OVAL, 8.5, TOP + .62 + .44 * n, .22, .22, colour)
        s.text(8.85, TOP + .56 + .44 * n, 3.9, .35, label, 15)
    s.text(8.5, TOP + 2.2, 4.2, .4, "Four conflicts, each explained", 20, NAVY, True)
    s.text(8.5, TOP + 2.75, 4.2, 2.2, ["A day has too much work", "Three deadlines within two days",
                                      "Not enough hours before a deadline", "A prerequisite finishes too late"],
           15, gap=6, bullet=True)

    # 13 ----------------------------------------------------------- dependencies
    s = slide("Dependencies in the right order", "Show the refusal live in the demonstration. The circle check "
              "is a depth-first search along the prerequisite links.")
    for n, name in enumerate(("Write the SRS", "Write the SDS", "Build the code")):
        y = TOP + 1.0 * n
        s.shape(ROUND, LEFT + .2, y, 2.5, .62, NAVY if n < 2 else TEAL, name, 16, WHITE, True)
        if n:
            s.arrow(LEFT + 1.45, y - .36, LEFT + 1.45, y - .02)
    s.text(LEFT + 3.0, TOP + .62, 1.9, .4, "must come before", 14, GREY)
    s.text(LEFT + 3.0, TOP + 1.62, 1.9, .4, "must come before", 14, GREY)
    s.text(LEFT, TOP + 3.0, 4.7, 2, ["A task cannot be completed before its prerequisites",
                                    "A link that would close a circle is refused",
                                    "The schedule and the conflicts use the same links"], 16, gap=6, bullet=True)
    s.picture(SHOTS / "06_blocked_completion.png", 5.75, TOP, w=6.98,
              alt="StudyFlow refuses to complete a task before its prerequisite")
    s.text(5.75, TOP + 4.5, 6.9, .4, "StudyFlow names the prerequisite that is missing", 14, GREY)

    # 14 --------------------------------------------------------------- schedule
    s = slide("Study schedule with reasons", "The rule is earliest deadline first, prerequisites before the tasks "
              "that need them. A task that does not fit is listed with its reason and is never dropped in silence.")
    for n, (head, what) in enumerate((("Order", "Prerequisites first, then the earliest deadline, then priority"),
                                      ("Allocate", "Fill the free study hours before the deadline"),
                                      ("Check", "A task that does not fit gives its hours back"),
                                      ("Report", "Each unscheduled task has a reason"))):
        y = TOP + 1.22 * n
        s.shape(OVAL, LEFT, y + .05, .6, .6, TEAL, str(n + 1), 18, WHITE, True)
        s.text(LEFT + .85, y, 3.7, .4, head, 20, NAVY, True)
        s.text(LEFT + .85, y + .42, 3.7, .7, what, 15)
    s.picture(SHOTS / "11_schedule.png", 5.5, TOP, w=7.23, alt="Generated study schedule")

    # 15 -------------------------------------------------------------- interface
    s = slide("The interface", "These are screenshots of the running program with the demonstration data. Switch "
              "to the live demonstration here if there is time.")
    for n, (name, label) in enumerate((("01_login", "Login"), ("04_tasks", "Tasks"), ("05_courses", "Courses"),
                                       ("09_conflicts", "Conflicts"), ("10_study_hours", "Study hours"),
                                       ("13_analytics", "Analytics"))):
        x, y = LEFT + 4.13 * (n % 3), TOP - .1 + 2.75 * (n // 3)
        s.picture(SHOTS / f"{name}.png", x, y, w=3.65, alt=f"{label} page")
        s.text(x, y + 2.33, 3.65, .3, label, 14, NAVY, True)

    # 16 ---------------------------------------------------------------- testing
    checks = [(title.split(" (")[0], sum(len(results[module, name]) for c in cases for name in c.tests.split()))
              for title, module, cases in GROUPS]
    s = slide("What testing proves", "Say what the tests show and what they do not show. Testing proves that the "
              "listed cases work. It cannot prove that no other fault exists.")
    s.bars(LEFT - .1, TOP - .1, 6.5, 5.35, [c[0].replace("Authorization and data isolation", "Data isolation")
           .replace("Courses, tasks and database", "Courses and tasks").replace("Pages and structure", "Pages")
           for c in checks], [c[1] for c in checks], "Automated checks per group")
    for n, (big, small) in enumerate(((f"{totals['passed']} of {totals['tests']}", "pytest checks passed"),
                                      (f"{browser_passed} of {len(browser)}", "browser steps passed"))):
        s.shape(ROUND, 7.2 + 2.85 * n, TOP, 2.68, 1.45, NAVY)
        s.text(7.2 + 2.85 * n, TOP + .2, 2.68, .6, big, 28, WHITE, True, PP_ALIGN.CENTER)
        s.text(7.2 + 2.85 * n, TOP + .88, 2.68, .4, small, 14, MINT, align=PP_ALIGN.CENTER)
    s.text(7.2, TOP + 1.75, 5.5, .4, "Testing proves that", 20, NAVY, True)
    s.text(7.2, TOP + 2.25, 5.5, 1.5, ["the scores and hours equal the values worked out by hand",
                                      "one student cannot reach the data of another",
                                      "bad tokens and invalid input are refused"], 15, gap=4, bullet=True)
    s.text(7.2, TOP + 3.65, 5.5, .4, "It does not prove", 20, NAVY, True)
    s.text(7.2, TOP + 4.15, 5.5, 1, ["that no other fault exists",
                                    "behaviour under heavy use or in other browsers"], 15, gap=4, bullet=True)

    # 17 ------------------------------------------------------------- GitHub, CI
    ran = other.get("CI-01", {}).get("status") == "Pass"
    s = slide("GitHub and continuous integration", "Open the Actions tab during the talk if the workflow has "
              "run. If it has not run yet, say so.")
    for n, (head, what) in enumerate((("Push", "A member pushes a branch or opens a pull request"),
                                      ("Install", "Python 3.11 and 3.13 on a clean Ubuntu machine"),
                                      ("Test", f"All {totals['tests']} checks run with a test-only secret"),
                                      ("Report", "A failed test turns the run red and shows its name"))):
        x = LEFT + 3.11 * n
        s.shape(ROUND, x, TOP, 2.8, 1.9, TEAL if n in (0, 3) else NAVY)
        s.text(x + .22, TOP + .22, 2.4, .4, head, 20, WHITE, True)
        s.text(x + .22, TOP + .75, 2.4, 1.1, what, 15, WHITE)
        if n:
            s.arrow(x - .29, TOP + .95, x - .02, TOP + .95)
    s.text(LEFT, TOP + 2.35, 5.8, .4, "How three members work together", 20, NAVY, True)
    s.text(LEFT, TOP + 2.9, 5.7, 2.2, ["One branch for each change", "A pull request reviewed by another member",
                                     "Merge only when the tests are green",
                                     "The secret stays in .env and in GitHub Secrets"], 16, gap=6, bullet=True)
    s.shape(ROUND, 6.85, TOP + 2.35, 5.88, 2.45)
    s.text(7.1, TOP + 2.55, 5.4, .4, "Status of the workflow", 20, NAVY, True)
    status = ([other["CI-01"].get("actual", "The workflow succeeded on GitHub."), f"Repository: {team['repository']}"]
              if ran else ["Not executed on GitHub yet. The repository is still to be created.",
                           f"The same tests passed locally: {totals['passed']} of {totals['tests']}."])
    s.text(7.1, TOP + 3.1, 5.4, 1.6, status, 16, gap=8)

    # 18 ------------------------------------------------------------- conclusion
    s = slide("Conclusion and future work", "Close with the three questions from the start: what first, is it "
              "realistic, where are the problems. Then invite questions.", True)
    s.text(LEFT, TOP + .1, 5.8, .5, "What was achieved", 22, MINT, True)
    s.text(LEFT, TOP + .75, 5.6, 3.6, ["A working planner for several students with separate data",
                                     "Clear rules for priority, workload, conflicts and schedule",
                                     "Every requirement traced to the design and to tests",
                                     "Limits and open points stated openly"], 18, WHITE, gap=12, bullet=True)
    s.text(7.0, TOP + .1, 5.7, .5, "What could come next", 22, MINT, True)
    s.text(7.0, TOP + .75, 5.7, 3.6, ["Password reset and a limit on failed logins",
                                     "Holidays and other single days", "Reminders before a deadline",
                                     "Import of deadlines from a calendar file",
                                     "Comparison of estimated and actual hours"], 18, WHITE, gap=12, bullet=True)
    s.text(LEFT, 6.2, 12.1, .6, "Thank you. Questions?", 28, WHITE, True)

    props = deck.core_properties
    props.title, props.author, props.subject = "StudyFlow", "StudyFlow project team", "CSC3109 semester project"
    target = ROOT / "reports" / "Project_Presentation.pptx"
    deck.save(target)
    print(f"{target.relative_to(ROOT)}: {len(deck.slides)} slides")


if __name__ == "__main__":
    main()
