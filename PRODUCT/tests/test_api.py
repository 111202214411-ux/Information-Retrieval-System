from bantu import KlienMasuk

from app.main import app


def client():
    return KlienMasuk(app)


def test_kesehatan_dan_data_contoh():
    with client() as c:
        assert c.get("/api/health").json()["buku"] >= 20


def test_cari_judul_dan_sorotan():
    with client() as c:
        r = c.get("/api/search", params={"q": "bumi manusia"}).json()
        assert r["results"][0]["judul"] == "Bumi Manusia"
        assert set(r["results"][0]["cocok"]) == {"bumi", "manusia"}


def test_cari_nama_penulis_tanpa_judul_cocok():
    with client() as c:
        r = c.get("/api/search", params={"q": "tere"}).json()
        assert r["dari_penulis"] is True
        assert r["penulis"][0]["nama"] == "Tere Liye"
        assert all(b["pengarang"] == "Tere Liye" for b in r["results"])


def test_filter_jenis_dan_genre():
    with client() as c:
        r = c.get("/api/books", params={"genre": "Fantasi", "jenis": "komik"}).json()
        assert r["total"] > 0
        assert all(b["jenis"] == "komik" for b in r["results"])
        assert all("Fantasi" in [b["genre"], *b["genre_tambahan"]] for b in r["results"])
        assert c.get("/api/books", params={"genre": "Tidak ada"}).status_code == 422


def test_saran_dan_halaman_penulis():
    with client() as c:
        s = c.get("/api/suggest", params={"q": "bu"}).json()
        assert 0 < len(s["judul"]) <= 5
        a = c.get("/api/authors/andrea-hirata").json()
        tahun = [b["tahun"] for b in a["buku"]]
        assert tahun == sorted(tahun)       # urut dari terbit paling lama


def test_buku_dengan_dua_penulis():
    with client() as c:
        r = c.get("/api/search", params={"q": "death note"}).json()
        names = [p["nama"] for p in r["results"][0]["penulis"]]
        assert names == ["Tsugumi Ohba", "Takeshi Obata"]


def test_buku_tidak_ada():
    with client() as c:
        assert c.get("/api/books/99999").status_code == 404


def test_buku_tim_bookshelf_paling_depan():
    with client() as c:
        for params in ({}, {"urut": "tahun"}, {"jenis": "komik"}, {"genre": "Fantasi"}):
            rows = c.get("/api/books", params=params).json()["results"]
            flags = [b["tim_bookshelf"] for b in rows]
            assert flags == sorted(flags, reverse=True), params   # semua True dulu, baru False
            assert flags[0] is True
        # pencarian tetap urut relevansi, tidak dipaksa
        r = c.get("/api/search", params={"q": "bumi manusia"}).json()
        assert r["results"][0]["judul"] == "Bumi Manusia"


def test_keterangan_sampul_bukan_asli():
    with client() as c:
        books = {b["judul"]: b for b in c.get("/api/books", params={"limit": 100}).json()["results"]}
        for judul in ("Azab dan Sengsara", "Student Hidjo"):
            assert books[judul]["sampul"]
            assert "Bukan sampul asli" in books[judul]["keterangan_sampul"]
        assert books["Bumi Manusia"]["keterangan_sampul"] is None


def test_buku_domain_publik_bisa_dibaca_dan_tanda_tidak_lengkap():
    with client() as c:
        books = {b["judul"]: b for b in c.get("/api/books", params={"limit": 100}).json()["results"]}
        assert books["Azab dan Sengsara"]["bisa_dibaca"] and not books["Azab dan Sengsara"]["tidak_lengkap"]
        hidjo = books["Student Hidjo"]
        assert hidjo["bisa_dibaca"] and hidjo["tidak_lengkap"]
        assert "bab I–IV" in hidjo["keterangan_isi"]


def test_genre_lengkap_dengan_subgenre():
    from app.config import GENRE_TREE, SUBGENRE_INDUK
    with client() as c:
        daftar = c.get("/api/genres").json()
        assert [g["nama"] for g in daftar] == [g for g, _, _ in GENRE_TREE] and len(daftar) == 16
        assert len(SUBGENRE_INDUK) == sum(len(s) for _, _, s in GENRE_TREE)       # nama subgenre unik
        sastra = next(g for g in daftar if g["nama"] == "Sastra")
        klasik = next(s for s in sastra["subgenre"] if s["nama"] == "Sastra klasik")
        r = c.get("/api/books", params={"genre": "Sastra", "subgenre": "Sastra klasik"}).json()
        assert klasik["jumlah"] == r["total"] >= 3
        assert {"Siti Nurbaya", "Azab dan Sengsara", "Student Hidjo"} <= {b["judul"] for b in r["results"]}
        assert c.get("/api/books", params={"subgenre": "Bukan subgenre"}).status_code == 422
        # setiap subgenre buku selalu milik salah satu genre buku itu
        for b in c.get("/api/books").json()["results"]:
            assert all(SUBGENRE_INDUK[s] in {b["genre"], *b["genre_tambahan"]} for s in b["subgenre"])
            assert len(b["genre_tambahan"]) <= 3
        silat = c.get("/api/cari-cerita", params={"q": "cerita silat"}).json()["results"]
        assert {b["judul"] for b in silat[:3]} == {"Panji Tengkorak", "Si Buta dari Gua Hantu", "Pendekar Layang-Layang"}
