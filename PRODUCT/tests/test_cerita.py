"""Uji tahap 3: cari dari cerita."""
import json

from bantu import KlienMasuk as TestClient

from app.config import DATA_DIR
from app.ir.cerita import StoryIndex, load_synonyms
from app.ir.semantik import SemanticIndex, rrf
from app.main import app


def test_contoh_dari_pengguna():
    with TestClient(app) as c:
        for q, want in [("tentara yang melawan para raksasa", "Attack on Titan"),
                        ("motor merah", "Akira"),
                        ("geng motor mengalahkan kekuatan supernatural", "Akira")]:
            r = c.get("/api/cari-cerita", params={"q": q}).json()
            assert r["results"][0]["judul"] == want, (q, [b["judul"] for b in r["results"][:3]])
            assert r["results"][0]["cocok"]
        assert "motor merah" in c.get("/api/cari-cerita", params={"q": "motor merah"}).json()["results"][0]["frasa"]


def test_evaluasi_kueri_uji():
    books = json.loads((DATA_DIR / "books.json").read_text(encoding="utf-8"))
    queries = json.loads((DATA_DIR / "uji_cerita.json").read_text(encoding="utf-8"))["kueri"]
    idx = StoryIndex(books, load_synonyms(DATA_DIR / "sinonim.json"))
    ranks = []
    for q, want in queries:
        titles = [books[h.doc]["judul"] for h in idx.search(q, 10)]
        ranks.append(titles.index(want) + 1 if want in titles else 99)
    p1 = sum(r == 1 for r in ranks) / len(ranks)
    assert p1 >= 0.9, p1


def test_sinonim_menolong():
    books = json.loads((DATA_DIR / "books.json").read_text(encoding="utf-8"))
    tanpa = StoryIndex(books, [])
    dengan = StoryIndex(books, load_synonyms(DATA_DIR / "sinonim.json"))
    assert tanpa.search("kisah para perompak") == []
    assert books[dengan.search("kisah para perompak")[0].doc]["judul"] == "One Piece"


def test_filter_jenis_dan_kueri_kosong():
    with TestClient(app) as c:
        r = c.get("/api/cari-cerita", params={"q": "robot", "jenis": "novel"}).json()
        assert all(b["jenis"] == "novel" for b in r["results"])
        assert c.get("/api/cari-cerita", params={"q": "   "}).json()["total"] == 0
        assert c.get("/api/cari-cerita", params={"q": "xyzzy qwerty"}).json()["total"] == 0


def test_rrf_dan_semantik_dengan_encoder_tiruan():
    assert [d for d, _ in rrf([[1, 2, 3], [3, 1]])][:2] == [1, 3]
    vocab = ["raksasa", "motor", "hantu"]
    enc = lambda texts: [[t.count(w) + 0.01 for w in vocab] for t in texts]  # noqa: E731
    idx = SemanticIndex(["raksasa raksasa", "motor merah", "hantu"], enc)
    assert idx.search("motor")[0][0] == 1


def test_jalur_hibrida_dengan_encoder_tiruan(monkeypatch):
    """Tanpa model sungguhan: encoder tiruan menandai buku 'robot' sebagai paling mirip maknanya."""
    from app.db import engine
    from app.services.search_service import SearchService

    def enc(texts):
        return [[1.0, 0.0] if ("robot" in t.lower() or t.startswith("query:")) else [0.0, 1.0] for t in texts]

    monkeypatch.setattr(SearchService, "encoder", staticmethod(enc))
    with TestClient(app):
        svc = SearchService(engine)
        r = svc.story_search("mesin pelayan yang salah mengerti")
        assert r["metode"] == "hibrida"
        assert {"Robo Warung", "Doraemon"} & {b["judul"] for b in r["results"][:2]}


def test_rekomendasi_dan_buku_mirip():
    with TestClient(app) as c:
        ids = {b["judul"]: b["id"] for b in c.get("/api/books").json()["results"]}
        mirip = c.get(f"/api/books/{ids['Laskar Pelangi']}/mirip").json()["results"]
        assert mirip[0]["judul"] == "Sang Pemimpi" and "Jilid" in mirip[0]["alasan"]
        assert all(m["alasan"] for m in mirip)
        r = c.get("/api/rekomendasi", params={"selesai": f"{ids['Doraemon']}", "ingin": f"{ids['Bumi']}"}).json()
        judul = [b["judul"] for b in r["results"]]
        assert "Doraemon" not in judul and "Bumi" not in judul        # yang sudah di Rak Saya tidak disarankan
        assert "Robo Warung" in judul[:5] and "Bulan" in judul[:5]
        assert all(b["karena"]["judul"] in ("Doraemon", "Bumi") for b in r["results"])
        assert c.get("/api/rekomendasi").json()["total"] == 0


def test_suasana_dan_peringatan():
    with TestClient(app) as c:
        moods = {m["nama"]: m["jumlah"] for m in c.get("/api/suasana").json()}
        assert moods["Lucu"] >= 3
        lucu = c.get("/api/books", params={"suasana": "Lucu"}).json()["results"]
        assert lucu and all("Lucu" in b["suasana"] for b in lucu)
        assert c.get("/api/books", params={"suasana": "Ngantuk"}).status_code == 422
        aot = next(b for b in c.get("/api/books").json()["results"] if b["judul"] == "Attack on Titan")
        assert "Kekerasan" in aot["peringatan"]


def test_open_graph_dan_pwa():
    with TestClient(app) as c:
        html = c.get("/?buku=22").text
        assert '<meta property="og:title" content="Attack on Titan' in html and "<!--META-->" not in html
        baca = c.get(f"/baca/{next(b['id'] for b in c.get('/api/books').json()['results'] if b['judul'] == 'Robo Warung')}").text
        assert 'og:image" content="https://testserver/api/books/' in baca
        assert c.get("/").text.count("og:image") == 1
        assert c.get("/sw.js").headers["content-type"].startswith("application/javascript")
        m = c.get("/manifest.webmanifest").json()
        assert m["start_url"] == "/" and any(i.get("purpose") == "maskable" for i in m["icons"])


def test_migrasi_database_lama(tmp_path):
    """Database tahap 1/2 (tanpa kolom suasana/peringatan/sumber) dilengkapi otomatis."""
    import sqlite3
    from sqlmodel import create_engine
    from app.db import init_db
    db = tmp_path / "lama.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE book (id INTEGER PRIMARY KEY, slug VARCHAR, judul VARCHAR, pengarang VARCHAR, jenis VARCHAR, "
                "genre VARCHAR, tahun INTEGER, penerbit VARCHAR, sinopsis VARCHAR, kata_kunci VARCHAR, seri VARCHAR, "
                "nomor_seri INTEGER, arah_baca VARCHAR, format VARCHAR, file_path VARCHAR, file_size INTEGER, "
                "cover_path VARCHAR, hak_akses VARCHAR, created_at DATETIME)")
    con.execute("INSERT INTO book (id, slug, judul, pengarang, jenis, genre, arah_baca, hak_akses) "
                "VALUES (1, 'a', 'A', 'B', 'novel', 'Fantasi', 'ltr', 'katalog')")
    con.commit(); con.close()
    init_db(create_engine(f"sqlite:///{db}"))
    cols = {r[1] for r in sqlite3.connect(db).execute("PRAGMA table_info(book)")}
    assert {"suasana", "peringatan", "sumber"} <= cols
    assert sqlite3.connect(db).execute("SELECT sumber FROM book").fetchone()[0] == "json"


def test_ciri_tokoh_dan_hasil_lemah_dibuang():
    with TestClient(app) as c:
        r = c.get("/api/cari-cerita", params={"q": "si rambut kuning yang ingin menjadi kepala desa"}).json()
        assert [b["judul"] for b in r["results"]] == ["Naruto"]
