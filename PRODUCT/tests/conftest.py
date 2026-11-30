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

# Bookshelf hanya melayani HTTPS, jadi TestClient memakai https://testserver secara default
import functools  # noqa: E402

from starlette import testclient  # noqa: E402

_init_asli = testclient.TestClient.__init__


@functools.wraps(_init_asli)
def _init_https(self, app, base_url="https://testserver", *args, **kwargs):
    _init_asli(self, app, base_url, *args, **kwargs)


testclient.TestClient.__init__ = _init_https
