"""Create the demonstration data.

    python -m src.database.seed                 add the two demo students if missing
    python -m src.database.seed --refresh-demo  delete ONLY the two demo students and add them again

Exactly two demo students are created, both with the password ``Demo1234``:

    demo1@test.com   7 courses, a heavy term with overloaded days and conflicts
    demo2@test.com   6 courses, a lighter and mostly realistic term

Running the script again changes nothing, and other accounts are never touched.
The data is fixed, not random. Deadlines are stored relative to the day of
seeding, so there are always overdue, current and future tasks; use
``--refresh-demo`` to move them forward before a demonstration.

Everything is created through the service layer (register, log in, use the JWT),
so the demo data obeys the same validation, ownership and prerequisite rules as
data typed in by a student.
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from typing import Optional

from src.auth import auth_service
from src.config import COMPLETED, IN_PROGRESS, PENDING
from src.database.db import init_db
from src.repositories import user_repo
from src.services import availability_service, course_service, task_service

DEMO_PASSWORD = "Demo1234"
C, I, P = COMPLETED, IN_PROGRESS, PENDING

# Each task: (title, days from today, importance, effort h, status, hours spent, prerequisites)
# Prerequisites are positions in the same course list, counted from 0.
DEMO_USERS = [
    {
        "name": "Ayesha Khan",
        "email": "demo1@test.com",
        "availability": {0: 5, 1: 5, 2: 5, 3: 5, 4: 4, 5: 8, 6: 7},
        "session": None,
        "courses": [
            ("CSC2101", "Data Structures and Algorithms", [
                ("Assignment 1: Linked list operations", -48, 3, 4, C, 4, []),
                ("Quiz 1: Arrays and complexity", -41, 2, 2, C, 2, []),
                ("Lab 4: Stack and queue implementation", -33, 3, 3, C, 3, [0]),
                ("Midterm exam preparation", -24, 5, 10, C, 10, []),
                ("Assignment 2: Binary search trees", -12, 4, 6, C, 6, [0]),
                ("Lab 7: Heap and priority queue", -2, 3, 3, I, 1, []),
                ("Quiz 3: Tree traversals", 2, 3, 2, P, 0, []),
                ("Assignment 3: Graph algorithms", 6, 4, 8, I, 2, [4]),
                ("Sorting algorithms comparison report", 15, 3, 5, P, 0, []),
                ("Final exam preparation", 33, 5, 10, P, 0, [3]),
            ]),
            ("CSC2203", "Database Management Systems", [
                ("Assignment 1: Relational algebra", -45, 3, 3, C, 3, []),
                ("Quiz 1: Keys and constraints", -38, 2, 1.5, C, 1.5, []),
                ("Lab 3: SQL joins and subqueries", -30, 3, 3, C, 3, []),
                ("Midterm exam preparation", -21, 5, 9, C, 9, []),
                ("Library project: ER diagram", -7, 4, 4, C, 4, []),
                ("Library project: Normalized schema", 1, 4, 3, I, 1, [4]),
                ("Library project: SQL queries", 5, 4, 6, P, 0, [5]),
                ("Quiz 3: Normal forms", 4, 3, 2, P, 0, []),
                ("Library project: Final submission", 9, 5, 7, P, 0, [4, 5, 6]),
                ("Lab 9: Transactions and locking", 18, 3, 3, P, 0, []),
                ("Final exam preparation", 35, 5, 9, P, 0, [3]),
            ]),
            ("CSC3109", "Introduction to Software Engineering", [
                ("Quiz 1: Process models", -43, 2, 1.5, C, 1.5, []),
                ("Assignment 1: Requirements elicitation", -36, 3, 4, C, 4, []),
                ("Midterm exam preparation", -20, 5, 8, C, 8, []),
                ("Semester project: SRS document", -9, 5, 8, C, 8, [1]),
                ("Semester project: SDS with UML diagrams", 3, 5, 9, I, 4, [3]),
                ("Quiz 3: Design patterns", 3, 3, 2, P, 0, []),
                ("Semester project: Core implementation", 10, 5, 14, I, 6, [3, 4]),
                ("Semester project: Unit and integration tests", 13, 5, 7, P, 0, [6]),
                ("Semester project: STS document", 14, 4, 5, P, 0, [7]),
                ("Semester project: Presentation slides", 12, 4, 3, P, 0, [7, 8]),
                ("Assignment 3: Code review exercise", 22, 3, 3, P, 0, []),
                ("Final exam preparation", 37, 5, 8, P, 0, [2]),
            ]),
            ("CSC3201", "Operating Systems", [
                ("Lab 1: Linux shell commands", -46, 2, 2, C, 2, []),
                ("Assignment 1: Process scheduling simulation", -31, 4, 6, C, 6, [0]),
                ("Midterm exam preparation", -22, 5, 9, C, 9, []),
                ("Lab 6: Semaphores and mutex", -4, 3, 3, C, 3, []),
                ("Quiz 2: Deadlocks", 2, 3, 2, P, 0, []),
                ("Assignment 2: Banker's algorithm", 7, 4, 5, P, 0, [3]),
                ("Lab 8: Page replacement algorithms", 16, 3, 3, P, 0, []),
                ("Memory management case study", 24, 3, 5, P, 0, [6]),
                ("Final exam preparation", 34, 5, 9, P, 0, [2]),
            ]),
            ("CSC3205", "Compiler Construction", [
                ("Assignment 1: Regular expressions and DFA", -40, 3, 4, C, 4, []),
                ("Lab 2: Lexical analyzer in Flex", -29, 4, 5, C, 5, [0]),
                ("Midterm exam preparation", -19, 5, 9, C, 9, []),
                ("Quiz 2: First and follow sets", -10, 3, 2, C, 2, []),
                ("Assignment 2: LL(1) parsing table", 3, 4, 5, I, 3.5, [3]),
                ("Lab 6: Parser in Bison", 8, 4, 6, P, 0, [1, 4]),
                ("Mini compiler: Semantic analysis", 17, 5, 9, P, 0, [5]),
                ("Mini compiler: Code generation", 27, 5, 10, P, 0, [6]),
                ("Mini compiler: Demonstration", 30, 4, 3, P, 0, [7]),
                ("Final exam preparation", 38, 5, 9, P, 0, [2]),
            ]),
            ("CSC2301", "Computer Networks", [
                ("Lab 2: Wireshark packet capture", -37, 3, 3, C, 3, []),
                ("Assignment 1: OSI and TCP/IP models", -28, 3, 3, C, 3, []),
                ("Midterm exam preparation", -18, 5, 8, C, 8, []),
                ("Assignment 2: IP subnetting", -5, 4, 4, C, 4, [1]),
                ("Quiz 3: Routing protocols", 4, 3, 2, P, 0, []),
                ("Lab 8: Packet Tracer network design", 11, 4, 5, P, 0, [3]),
                ("Socket programming chat application", 20, 4, 8, P, 0, []),
                ("Final exam preparation", 36, 5, 8, P, 0, [2]),
            ]),
            ("CSC3301", "Artificial Intelligence", [
                ("Assignment 1: Intelligent agents essay", -42, 2, 3, C, 3, []),
                ("Lab 3: BFS and DFS in Python", -27, 3, 3, C, 3, []),
                ("Midterm exam preparation", -17, 5, 8, C, 8, []),
                ("Assignment 2: A* search on a city map", -6, 4, 4, P, 0, [1]),
                ("Quiz 2: Heuristic functions", 5, 3, 2, P, 0, []),
                ("Lab 7: Minimax tic-tac-toe", 12, 3, 4, P, 0, [1]),
                ("Knowledge representation worksheet", 21, 2, 3, P, 0, []),
                ("Term paper: Constraint satisfaction", 28, 4, 9, P, 0, []),
                ("Final exam preparation", 39, 5, 8, P, 0, [2]),
            ]),
        ],
    },
    {
        "name": "Bilal Ahmed",
        "email": "demo2@test.com",
        "availability": {0: 6, 1: 6, 2: 7, 3: 6, 4: 4, 5: 8, 6: 7},
        "session": 2.0,
        "courses": [
            ("CSC3109", "Introduction to Software Engineering", [
                ("Quiz 1: Agile and Scrum", -44, 2, 1.5, C, 1.5, []),
                ("Assignment 1: User stories", -35, 3, 3, C, 3, []),
                ("Midterm exam preparation", -20, 5, 7, C, 7, []),
                ("Clinic system: SRS", -8, 4, 6, C, 6, [1]),
                ("Clinic system: Class and sequence diagrams", 6, 4, 5, I, 2, [3]),
                ("Clinic system: Prototype", 16, 5, 9, P, 0, [4]),
                ("Quiz 3: Software testing", 11, 3, 2, P, 0, []),
                ("Clinic system: Test report", 25, 4, 4, P, 0, [5]),
                ("Final exam preparation", 37, 5, 8, P, 0, [2]),
            ]),
            ("CSC2203", "Database Management Systems", [
                ("Lab 1: Creating tables in SQLite", -41, 2, 2, C, 2, []),
                ("Assignment 1: ER modelling", -32, 3, 4, C, 4, []),
                ("Midterm exam preparation", -21, 5, 7, C, 7, []),
                ("Assignment 2: Normalization to 3NF", -3, 4, 4, C, 4, [1]),
                ("Lab 7: Views and triggers", 8, 3, 3, P, 0, []),
                ("Inventory database: Implementation", 19, 4, 7, P, 0, [3, 4]),
                ("Inventory database: Report", 24, 3, 3, P, 0, [5]),
                ("Final exam preparation", 35, 5, 8, P, 0, [2]),
            ]),
            ("CSC2401", "Object Oriented Programming", [
                ("Lab 2: Classes and objects", -47, 2, 2, C, 2, []),
                ("Assignment 1: Bank account system", -39, 3, 4, C, 4, [0]),
                ("Quiz 1: Inheritance", -30, 2, 1, C, 1, []),
                ("Midterm exam preparation", -19, 5, 6, C, 6, []),
                ("Lab 6: Polymorphism", -11, 3, 2, C, 2, []),
                ("Assignment 2: Library management in Java", -2, 4, 5, I, 4, [1, 4]),
                ("Quiz 3: Exception handling", 7, 3, 1.5, P, 0, []),
                ("Lab 9: File handling", 14, 3, 2, P, 0, []),
                ("GUI calculator project", 26, 4, 6, P, 0, [7]),
                ("Final exam preparation", 34, 5, 7, P, 0, [3]),
            ]),
            ("CSC3105", "Computer Architecture", [
                ("Assignment 1: Number systems", -40, 2, 2, C, 2, []),
                ("Lab 3: Logic gates simulation", -29, 3, 2, C, 2, []),
                ("Midterm exam preparation", -18, 5, 6, C, 6, []),
                ("Assignment 2: Instruction pipelining", 5, 3, 3, I, 1, [0]),
                ("Quiz 2: Cache memory", 13, 3, 2, P, 0, []),
                ("Lab 7: Assembly programming", 18, 3, 4, P, 0, [3]),
                ("RISC and CISC comparison report", 27, 3, 4, P, 0, []),
                ("Final exam preparation", 36, 5, 7, P, 0, [2]),
            ]),
            ("MTH2201", "Probability and Statistics", [
                ("Problem set 1: Descriptive statistics", -43, 2, 2, C, 2, []),
                ("Quiz 1: Probability rules", -34, 3, 1.5, C, 1.5, []),
                ("Midterm exam preparation", -17, 5, 6, C, 6, []),
                ("Problem set 3: Random variables", -6, 3, 3, C, 3, [0]),
                ("Problem set 4: Normal distribution", 7, 3, 3, P, 0, [3]),
                ("Quiz 3: Sampling", 15, 3, 1.5, P, 0, [4]),
                ("Survey data analysis project", 29, 4, 7, P, 0, [4]),
                ("Final exam preparation", 33, 5, 8, P, 0, [2]),
            ]),
            ("CSC3301", "Artificial Intelligence", [
                ("Lab 1: Python for AI", -45, 2, 2, C, 2, []),
                ("Assignment 1: State space search", -31, 3, 4, C, 4, [0]),
                ("Midterm exam preparation", -16, 5, 6, C, 6, []),
                ("Quiz 2: Game trees", -9, 3, 1.5, C, 1.5, []),
                ("Assignment 2: 8-puzzle solver", 9, 4, 5, P, 0, [1]),
                ("Lab 7: Expert system rules", 17, 3, 3, P, 0, []),
                ("Presentation: Ethics of AI", 22, 3, 3, P, 0, []),
                ("Maze solver mini project", 31, 4, 7, P, 0, [4]),
                ("Final exam preparation", 38, 5, 8, P, 0, [2]),
            ]),
        ],
    },
]


def _create_user(spec: dict, today: date) -> dict[str, int]:
    user = auth_service.register(spec["name"], spec["email"], DEMO_PASSWORD, DEMO_PASSWORD)
    try:
        token, _ = auth_service.login(spec["email"], DEMO_PASSWORD)
        availability_service.set_availability(token, spec["availability"])
        availability_service.set_preferred_session(token, spec["session"])
        tasks = links = 0
        for code, name, rows in spec["courses"]:
            course = course_service.create_course(token, name, code)
            ids: list[int] = []
            for title, offset, importance, effort, status, spent, needs in rows:
                task = task_service.create_task(
                    token, course["id"], title, today + timedelta(days=offset), importance,
                    effort, status, spent, [ids[n] for n in needs], today=today)
                ids.append(task["id"])
                tasks += 1
                links += len(needs)
        return {"courses": len(spec["courses"]), "tasks": tasks, "prerequisites": links}
    except Exception:
        user_repo.delete(user.id)  # never leave a half-filled demo account behind
        raise


def seed(today: Optional[date] = None, refresh_demo: bool = False) -> dict[str, Optional[dict]]:
    """Return ``{email: counts}``; counts is ``None`` when the account already existed."""
    init_db()
    summary: dict[str, Optional[dict]] = {}
    for spec in DEMO_USERS:
        existing = user_repo.get_by_email(spec["email"])
        if existing and refresh_demo:
            user_repo.delete(existing["id"])
            existing = None
        summary[spec["email"]] = None if existing else _create_user(spec, today or date.today())
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Add the StudyFlow demonstration data.")
    parser.add_argument("--refresh-demo", action="store_true",
                        help="recreate the two demo students with deadlines relative to today")
    args = parser.parse_args()
    summary = seed(refresh_demo=args.refresh_demo)
    print(f"Database: {init_db()}")
    for email, counts in summary.items():
        if counts is None:
            print(f"  {email}: already present, left unchanged")
        else:
            print(f"  {email}: created with "
                  + ", ".join(f"{n} {what}" for what, n in counts.items()))
    print(f"Demo password for both: {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
