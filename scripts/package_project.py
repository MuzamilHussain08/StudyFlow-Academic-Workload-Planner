"""Build dist/StudyFlow_CSC3109_Semester_Project.zip for the submission.

Private and generated files (.env, databases, virtual environments, caches) are
left out. The script stops if something required is missing or looks secret.
"""
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist" / "StudyFlow_CSC3109_Semester_Project.zip"
FOLDER = "study-planner"
SKIP_FOLDERS = {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "dist", "node_modules",
                "test-results", ".idea", ".vscode"}
SKIP_FILES = re.compile(r"\.env|secrets\.toml|\.DS_Store|Thumbs\.db|~\$.*|.*\.(pyc|pyo|db|sqlite3?|log|zip)"
                        r"|.*\.db-(wal|shm|journal)")
REQUIRED = ["README.md", "requirements.txt", "app.py", ".env.example", ".gitignore", ".streamlit/config.toml",
            ".github/workflows/ci.yml", "src/database/schema.sql", "src/database/seed.py", "tests/conftest.py",
            "reports/SRS.docx", "reports/SDS.docx", "reports/STS.docx", "reports/Project_Presentation.pptx",
            "docs/SRS.md", "docs/SDS.md", "docs/STS.md", "docs/GITHUB_GUIDE.md",
            "docs/DEMO_AND_VIVA_GUIDE.md", "docs/evidence/pytest_output.txt", "docs/evidence/pytest_results.xml"]


def main() -> None:
    files = sorted(p for p in ROOT.rglob("*") if p.is_file()
                   and not SKIP_FOLDERS & set(p.relative_to(ROOT).parts)
                   and not SKIP_FILES.fullmatch(p.name))
    names = [p.relative_to(ROOT).as_posix() for p in files]
    if missing := [r for r in REQUIRED if r not in names]:
        sys.exit("Missing: " + ", ".join(missing))

    env = ROOT / ".env"
    match = re.search(r"^JWT_SECRET=(.+)$", env.read_text(encoding="utf-8"), re.M) if env.exists() else None
    secret = match[1].strip().strip("\"'").encode() if match else None
    if secret:
        for path in files:
            if path.name != ".env.example" and secret in path.read_bytes():
                sys.exit(f"The secret of .env was found in {path.relative_to(ROOT)}. Remove it first.")

    newest = max(p.stat().st_mtime for p in (ROOT / "docs").glob("S[RDT]S.md"))
    if any((ROOT / "reports" / f"{n}.docx").stat().st_mtime < newest - 3600 for n in ("SRS", "SDS", "STS")):
        print("Note: the Word reports are older than docs/. Consider running scripts/generate_reports.py.")

    TARGET.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path, name in zip(files, names):
            archive.write(path, f"{FOLDER}/{name}")
    print(f"{TARGET.relative_to(ROOT)}: {len(files)} files, {TARGET.stat().st_size / 1_000_000:.1f} MB")


if __name__ == "__main__":
    main()
