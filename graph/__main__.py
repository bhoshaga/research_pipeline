import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from graph.cli import main  # noqa: E402

main(sys.argv[1:])
