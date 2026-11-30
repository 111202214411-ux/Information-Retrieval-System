import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# database terpisah untuk pengujian
os.environ["BOOKSHELF_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
# berkas ebook & sampul hasil uji disalin ke folder sementara, bukan ke storage/
os.environ["BOOKSHELF_STORAGE"] = str(Path(tempfile.mkdtemp()) / "storage")
