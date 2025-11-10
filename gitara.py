# gitara.py
import sys
from gui_main import run_app
from git_utils import BASE_DIR


if __name__ == "__main__":
    base = BASE_DIR
    if len(sys.argv) > 1:
        base = sys.argv[1]
    run_app(base)
