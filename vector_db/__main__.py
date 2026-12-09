import os
import sys

# Make the project root importable (settings.py, graph/) when run as `python -m vector_db`.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vector_db.cli import main  # noqa: E402

main()
