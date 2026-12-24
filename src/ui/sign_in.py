"""The panel shown beside the login and registration forms."""
from src.ui import components as ui


def intro() -> None:
    ui.html(
        f'<div class="sf-intro"><img src="{ui.image_uri("logo.png")}" alt="StudyFlow">'
        "<div><h1>See what to study next, and whether it fits in your week.</h1>"
        "<p>Enter your courses, tasks and study hours. StudyFlow ranks the work, warns you about "
        "overloaded days and clashing deadlines, and builds a study schedule.</p></div>"
        "<footer>SZABIST University, Larkana Campus<br>CSC3109 Introduction to Software "
        "Engineering</footer></div>")
