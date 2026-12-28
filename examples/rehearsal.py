"""Write fictional old, broken and corrected ZIP releases in a new directory."""
from pathlib import Path
from zipfile import ZipFile
import sys


def make(folder):
    folder.mkdir()
    common = ["docs/NUL.txt", "icons/Play.svg", "config/base.ini"]
    for name, more in [("before", ["docs/old?.txt"]),
                       ("candidate", ["icons/play.svg", "log/10:05.txt"]),
                       ("revised", ["icons/replay.svg", "log/10-05.txt"]),
                       ("clean", ["icons/replay.svg", "log/10-05.txt"])]:
        with ZipFile(folder / (name + ".zip"), "x") as z:
            for path in common + more:
                if name == "clean" and path == "docs/NUL.txt":
                    path = "docs/empty.txt"
                z.writestr(path, b"fictional fixture\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Provide a new output directory")
    make(Path(sys.argv[1]))
