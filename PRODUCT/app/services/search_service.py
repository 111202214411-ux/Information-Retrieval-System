"""SearchService: membungkus ir.py dan indeks penulis.

Indeks dibangun sekali saat server menyala (dan dibangun ulang setelah data
berubah). Kalau ir.py diganti dengan milik proyek STKI, cukup sesuaikan
pemanggilan di `_build` dan `search`.
"""
from __future__ import annotations

import hashlib
import json
import pickle
import re
from collections import defaultdict
from threading import Lock

from sqlmodel import Session, select

from ..config import DATA_DIR, COVER_DIR, GENRE_NAMES, STORAGE_DIR, TIM_BOOKSHELF
from ..ir.ir import IRIndex
from ..models import Author, Book, BookAuthor, BookGenre
from ..ir.cerita import StoryIndex, load_synonyms
from ..ir.isi import IsiIndex
from ..ir.multibahasa import IndeksBahasa, baca_terjemahan, kamus_ui
from ..ir.semantik import SemanticIndex, load_encoder, rrf
from .author_index import AuthorIndex, slugify
from .ebook_service import EBOOK_DIR

SORTS = {"relevan", "judul", "tahun", "baru"}


def _sort(rows: list[dict], urut: str) -> list[dict]:
    if urut == "judul":
        return sorted(rows, key=lambda b: b["judul"].lower())
    if urut == "tahun":
        return sorted(rows, key=lambda b: (b["tahun"] is None, -(b["tahun"] or 0), b["judul"].lower()))
    if urut == "baru":
        return sorted(rows, key=lambda b: -b["id"])
    return rows  # relevan: urutan asli


_ISI_CACHE: dict = {}


VERSI_INDEKS_ISI = 5      # naikkan kalau cara membangun IsiIndex berubah (membatalkan cache di disk)
LABEL_ALUR = "Ringkasan alur"


def _isi_index(sumber: dict, kamus: set[str] | None, sinonim: list[list[str]] | None,
               bahasa: str = "id", tambahan: list[tuple[int, str, str]] | None = None) -> IsiIndex:
    """Indeks isi hanya dibangun ulang kalau berkas, kamus, sinonim, atau penggalan tambahannya berubah
    (rebuild() dipanggil tiap kali admin mengubah buku, padahal isi buku domain publik jarang berubah).
    Satu indeks per bahasa; yang besar (literatur dunia, ±8.000 penggalan) juga disimpan di disk
    (storage/.indeks-isi-*.pkl) supaya server tidak membangunnya ulang setiap kali menyala."""
    kunci = (VERSI_INDEKS_ISI, bahasa,
             tuple(sorted((d, p.name, p.stat().st_size, int(p.stat().st_mtime)) for d, p in sumber.items())),
             len(kamus or ()), hashlib.sha1("\n".join(sorted(kamus or ())).encode("utf-8")).hexdigest(),
             json.dumps(sinonim or [], sort_keys=True),
             json.dumps(tambahan or [], ensure_ascii=False))
    slot = f"{bahasa}-alur" if tambahan else bahasa
    if kunci in _ISI_CACHE.get(slot, {}):
        return _ISI_CACHE[slot][kunci]
    sidik = hashlib.sha1(repr(kunci).encode("utf-8")).hexdigest()[:16]
    berkas = STORAGE_DIR / f".indeks-isi-{slot}-{sidik}.pkl"
    ix = None
    if berkas.is_file():
        try:
            with berkas.open("rb") as f:
                ix = pickle.load(f)
        except Exception:                          # cache rusak / versi lama: bangun ulang
            ix = None
    if ix is None:
        ix = IsiIndex(sumber, kamus=kamus, synonyms=sinonim, bahasa=bahasa, tambahan=tambahan)
        try:
            STORAGE_DIR.mkdir(parents=True, exist_ok=True)
            for lama in STORAGE_DIR.glob(f".indeks-isi-{slot}-*.pkl"):
                if (lama.name.count("-alur-") > 0) == bool(tambahan):
                    lama.unlink(missing_ok=True)
            tmp = berkas.with_suffix(".tmp")
            with tmp.open("wb") as f:
                pickle.dump(ix, f, protocol=pickle.HIGHEST_PROTOCOL)
            tmp.replace(berkas)
        except OSError:
            pass
    _ISI_CACHE[slot] = {kunci: ix}
    return ix



def _skor_isi(ih) -> float:
    """Skor buku yang hanya cocok dari isi teks berbahasa lain (literatur dunia): cakupan kata kueri di satu penggalan,
    ditambah jumlah kata yang cocok (maks. 4) dan kedekatannya. Satu kata saja hanya cukup kalau khas satu buku
    (nama tokoh); kata umum ("hantu") yang muncul di banyak buku tidak memberi skor dari isi."""
    if len(ih.kata) < 2 and not ih.unik:
        return 0.0
    return (0.25 * ih.score + 0.05 * min(len(ih.kata), 4) + (0.08 if ih.dekat else 0.0)
            + 0.02 * min(ih.jumlah - 1, 5))


# hasil cari dari cerita di bawah 50% skor hasil teratas tidak ditampilkan
RASIO_GABUNG = 0.5

class SearchService:
    def __init__(self, engine):
        self.engine = engine
        self._lock = Lock()
        self.rebuild()

    # ---------- pembangunan indeks ----------
    def rebuild(self) -> None:
        with self._lock, Session(self.engine) as s:
            books = s.exec(select(Book).order_by(Book.id)).all()
            authors = s.exec(select(Author).order_by(Author.nama)).all()
            links = s.exec(select(BookAuthor)).all()
            extra = s.exec(select(BookGenre)).all()

        genres_of: dict[int, list[str]] = defaultdict(list)
        for g in extra:
            genres_of[g.book_id].append(g.genre)
        author_by_id = {a.id: a for a in authors}
        authors_of: dict[int, list[Author]] = defaultdict(list)
        books_of: dict[int, list[int]] = defaultdict(list)
        for link in links:
            authors_of[link.book_id].append(author_by_id[link.author_id])
            books_of[link.author_id].append(link.book_id)

        self.books = [self._to_dict(b, genres_of[b.id], authors_of[b.id]) for b in books]
        # path berkas disimpan terpisah supaya tidak ikut terkirim ke klien
        self.files = {b.id: EBOOK_DIR / b.file_path for b in books if b.file_path}
        self.series_of: dict[str, list[dict]] = defaultdict(list)
        for b in self.books:
            if b["seri_slug"]:
                self.series_of[b["seri_slug"]].append(b)
        for rows in self.series_of.values():
            rows.sort(key=lambda b: (b["nomor_seri"] or 0, b["judul"].lower()))
        self.by_id = {b["id"]: b for b in self.books}
        self.by_slug = {b["slug"]: b for b in self.books}
        self.title_index = IRIndex([b["judul"] for b in self.books])
        self.authors = [
            {"id": a.id, "nama": a.nama, "slug": a.slug, "jumlah_buku": len(books_of[a.id]),
             "buku": books_of[a.id]}
            for a in authors
        ]
        self.author_index = AuthorIndex([a["nama"] for a in self.authors])
        # cari dari cerita: sinopsis + kata kunci (+ embedding bila diaktifkan)
        sinonim = load_synonyms(DATA_DIR / "sinonim.json")
        # subgenre ikut jadi kata kunci cerita ("cerita silat", "kisah cinta tragis", "sastra klasik")
        self.story_index = StoryIndex([{**b, "kata_kunci": b["kata_kunci"] + b["subgenre"]} for b in self.books], sinonim)
        # ... ditambah isi lengkap buku domain publik (EPUB), supaya adegan/tokoh/tempat yang tidak
        # disebut di sinopsis tetap bisa ditemukan. Buku berhak cipta tidak pernah diindeks isinya.
        # Satu indeks per bahasa isi buku: bahasa Indonesia memakai stemmer & sinonim bahasa Indonesia,
        # buku berbahasa lain (literatur dunia) memakai tokenisasi bahasa itu.
        dapat_dibaca = {i: b for i, b in enumerate(self.books)
                        if b["hak_akses"] == "domain_publik" and b["format"] == "epub"
                        and self.files.get(b["id"]) and self.files[b["id"]].is_file()}
        sumber = {i: self.files[b["id"]] for i, b in dapat_dibaca.items() if b["bahasa"] == "id"}
        # ... ditambah ringkasan alur per adegan (bahasa Indonesia, data/alur.json) untuk buku yang isinya
        # berbahasa lain, supaya "kroket dengan flamingo" menemukan Alice walau teksnya berbahasa Inggris
        alur = {}
        if (DATA_DIR / "alur.json").is_file():
            alur = json.loads((DATA_DIR / "alur.json").read_text(encoding="utf-8"))
        tambahan = [(i, LABEL_ALUR, teks) for i, b in enumerate(self.books)
                    for teks in alur.get(b["judul"], []) if b["bahasa"] != "id"]
        self.isi = _isi_index(sumber, self.story_index.dictionary, sinonim)
        # indeks terpisah supaya ringkasan alur tidak menggeser bobot (idf) indeks teks bahasa Indonesia
        self.isi_alur = _isi_index({}, self.story_index.dictionary, sinonim, bahasa="id", tambahan=tambahan)
        self.isi_lain: dict[str, IsiIndex] = {}
        for kode in sorted({b["bahasa"] for b in dapat_dibaca.values()} - {"id"}):
            src = {i: self.files[b["id"]] for i, b in dapat_dibaca.items() if b["bahasa"] == kode}
            self.isi_lain[kode] = _isi_index(src, None, None, bahasa=kode)
        self.pos = {b["id"]: i for i, b in enumerate(self.books)}
        self._story_sim: dict[int, dict[int, tuple[float, list[str]]]] = {}
        self._bahasa: dict[str, tuple] = {}          # kode -> (terjemahan, indeks), dibangun saat dipakai
        encoder = self.encoder if self.encoder is not None else load_encoder()
        self.semantic = SemanticIndex([self._story_text(b) for b in self.books], encoder) if encoder else None

    encoder = None  # bisa diisi encoder buatan sendiri (dipakai di tes)

    @staticmethod
    def _story_text(b: dict) -> str:
        return f"{b['sinopsis'] or ''} {', '.join(b['kata_kunci'])}".strip()

    @staticmethod
    def _to_dict(b: Book, extra_genres: list[str], authors: list[Author]) -> dict:
        cover = COVER_DIR / b.cover_path if b.cover_path else None
        has_cover = bool(cover) and cover.exists()
        return {
            "id": b.id, "slug": b.slug, "judul": b.judul, "pengarang": b.pengarang,
            "penulis": [{"nama": a.nama, "slug": a.slug} for a in authors],
            "jenis": b.jenis, "genre": b.genre, "genre_tambahan": extra_genres,
            "subgenre": [x.strip() for x in (b.subgenre or "").split(",") if x.strip()],
            "tahun": b.tahun, "penerbit": b.penerbit, "sinopsis": b.sinopsis,
            "kata_kunci": [k.strip() for k in (b.kata_kunci or "").split(",") if k.strip()],
            "seri": b.seri, "nomor_seri": b.nomor_seri, "arah_baca": b.arah_baca,
            "bahasa": b.bahasa or "id",
            "seri_slug": slugify(b.seri) if b.seri else None,
            "tim_bookshelf": any(a.nama == TIM_BOOKSHELF for a in authors),
            "suasana": [x.strip() for x in (b.suasana or "").split(",") if x.strip()],
            "peringatan": [x.strip() for x in (b.peringatan or "").split(",") if x.strip()],
            "sumber": b.sumber or "json",
            "hak_akses": b.hak_akses, "format": b.format if b.file_path else None,
            "bisa_dibaca": b.hak_akses in ("domain_publik", "izin") and bool(b.file_path),
            # ?v= berubah setiap sampul diganti, jadi cache browser tidak menampilkan sampul lama
            "sampul": f"/api/books/{b.id}/cover?v={int(cover.stat().st_mtime)}" if has_cover else None,
            "keterangan_sampul": b.keterangan_sampul if has_cover else None,
            "keterangan_isi": b.keterangan_isi, "tidak_lengkap": bool(b.tidak_lengkap),
            "warna": (b.id or 0) % 8,
        }

    # ---------- daftar & filter ----------
    def list_books(self, genre: str | None = None, jenis: str | None = None,
                   penulis: str | None = None, urut: str = "judul", suasana: str | None = None,
                   subgenre: str | None = None) -> list[dict]:
        rows = self.books
        if subgenre:
            rows = [b for b in rows if subgenre in b["subgenre"]]
        if suasana:
            rows = [b for b in rows if suasana in b["suasana"]]
        if genre:
            rows = [b for b in rows if b["genre"] == genre or genre in b["genre_tambahan"]]
        if jenis:
            rows = [b for b in rows if b["jenis"] == jenis]
        if penulis:
            rows = [b for b in rows if any(p["slug"] == penulis for p in b["penulis"])]
            if urut == "judul":
                urut = "tahun_lama"
        if urut == "tahun_lama":
            return sorted(rows, key=lambda b: (b["tahun"] or 9999, b["judul"].lower()))
        rows = _sort(list(rows), urut if urut in SORTS else "judul")
        # buku Tim Bookshelf di depan (urutan di dalam kelompoknya tetap mengikuti pilihan urut)
        return sorted(rows, key=lambda b: not b["tim_bookshelf"])

    def moods(self) -> list[dict]:
        from ..config import SUASANA
        return [{"nama": m, "jumlah": len(self.list_books(suasana=m))} for m in SUASANA]

    def genres(self) -> list[dict]:
        from ..config import GENRE_TREE
        out = []
        for name, desc, subs in GENRE_TREE:
            rows = self.list_books(genre=name)
            out.append({"nama": name, "deskripsi": desc, "jumlah": len(rows),
                        "novel": sum(b["jenis"] == "novel" for b in rows),
                        "komik": sum(b["jenis"] == "komik" for b in rows),
                        "subgenre": [{"nama": sg, "jumlah": sum(sg in b["subgenre"] for b in rows)} for sg in subs]})
        return out

    # ---------- pencarian ----------
    def search_authors(self, q: str, limit: int = 3) -> list[dict]:
        out = []
        for h in self.author_index.search(q)[:limit]:
            a = self.authors[h.key]
            out.append({"nama": a["nama"], "slug": a["slug"], "jumlah_buku": a["jumlah_buku"]})
        return out

    def search(self, q: str, jenis: str | None = None, urut: str = "relevan", limit: int = 50) -> dict:
        q = (q or "").strip()
        hits = self.title_index.search(q) if q else []
        results = []
        for h in hits:
            b = self.books[h.doc]
            if jenis and b["jenis"] != jenis:
                continue
            results.append({**b, "skor": round(h.score, 4), "cocok": h.matched, "jenis_cocok": h.kind})
        results = _sort(results, urut if urut in SORTS else "relevan")[:limit]
        penulis = self.search_authors(q) if q else []
        dari_penulis = False
        if not results and penulis:
            # tidak ada judul yang cocok tapi ada penulis: tampilkan buku penulis teratas
            dari_penulis = True
            results = [{**b, "skor": 0.0, "cocok": [], "jenis_cocok": "penulis"}
                       for b in self.list_books(jenis=jenis, penulis=penulis[0]["slug"])][:limit]
            results = _sort(results, urut) if urut in SORTS - {"relevan"} else results
        return {"query": q, "total": len(results), "penulis": penulis,
                "dari_penulis": dari_penulis, "results": results}

    # ---------- bahasa lain ----------
    def bahasa(self, kode: str):
        """(terjemahan, indeks) untuk bahasa `kode`, atau None bila belum ada terjemahan cerita."""
        if not kode or kode == "id":
            return None
        if kode not in self._bahasa:
            terj = baca_terjemahan(kode)
            self._bahasa[kode] = (terj, IndeksBahasa(kode, self.books, terj, kamus_ui(kode))) if terj.buku else None
        return self._bahasa[kode]

    def terjemahan(self, kode: str) -> dict:
        """Sinopsis & keterangan buku dalam bahasa `kode` (per id buku) dan contoh kueri cari dari cerita."""
        x = self.bahasa(kode)
        if not x:
            return {"bahasa": kode, "buku": {}, "contoh": []}
        terj = x[0]
        buku = {}
        for b in self.books:
            t = terj.buku.get(b["judul"])
            if t:
                buku[b["id"]] = {k: t[k] for k in ("sinopsis", "keterangan_isi", "keterangan_sampul") if t.get(k)}
        return {"bahasa": kode, "buku": buku, "contoh": terj.contoh}

    def story_search(self, q: str, jenis: str | None = None, limit: int = 10, bahasa: str | None = None) -> dict:
        """Cari buku dari gambaran ceritanya ("tentara yang melawan para raksasa").

        `bahasa` = bahasa kueri (kode tampilan). Selain bahasa Indonesia, kueri juga dicocokkan ke indeks
        terjemahan bahasa itu (app/ir/multibahasa.py); skor akhir = skor tertinggi dari kedua indeks."""
        q = (q or "").strip()[:300]
        if not q:
            return {"query": q, "metode": "leksikal", "total": 0, "results": [], "tak_cocok": []}
        hits = self.story_index.search(q, top_k=30)
        by_doc = {h.doc: h for h in hits}
        lain = self.bahasa(bahasa) if bahasa else None
        hits_lain, tak_lain = lain[1].search(q) if lain else ([], [])
        by_lain = {h.doc: h for h in hits_lain}
        # gabungkan dengan pencarian di isi buku domain publik:
        # - buku yang sudah cocok dari sinopsis mendapat tambahan 0,2 × cakupan;
        # - buku yang hanya cocok dari isinya ditaruh di bawah hasil sinopsis yang kuat
        #   (skor 0,4 × cakupan, cakupan minimal 0,8, dan harus >= separuh skor teratas), supaya kata umum di teks
        #   yang panjang tidak menggeser buku yang sinopsisnya memang menggambarkan kueri.
        isi_id = self.isi.search(q)
        # ringkasan alur (bahasa Indonesia, ditulis tangan) untuk buku berbahasa lain: lebih padat dari teks
        # lengkap, jadi diberi bobot sedikit lebih besar (lihat skor di bawah)
        isi_alur = self.isi_alur.search(q)
        # isi lengkap buku berbahasa lain (mis. bahasa Inggris), dicari dengan kueri apa adanya
        isi_ln: dict = {}
        for ix in self.isi_lain.values():
            for d, ih in ix.search(q).items():
                if d not in isi_ln or ih.score > isi_ln[d].score:
                    isi_ln[d] = ih
        skor = {h.doc: h.score for h in hits}
        for d, ih in isi_id.items():
            # teks & ringkasan alur berbahasa Indonesia: aturan lama (0,4 × cakupan) yang sudah teruji;
            # satu kata saja hanya kalau khas satu buku (nama tokoh, mis. "Raskolnikov" di ringkasan alur)
            skor[d] = (skor[d] + 0.2 * ih.score if d in skor
                       else 0.4 * ih.score if (len(ih.kata) >= 2 or ih.unik) else 0.0)
        for d, ih in isi_alur.items():
            if d in isi_id:
                continue
            if len(ih.kata) < 2 and not ih.unik:
                continue                       # satu kata umum (atau sinonimnya) tidak cukup sebagai bukti adegan
            isi_id[d] = ih
            skor[d] = skor[d] + 0.2 * ih.score if d in skor else 0.5 * ih.score
        if lain:
            # bobot tiap indeks = bagian kata kueri yang dikenalnya, supaya kata asing yang kebetulan sama
            # ("man" dalam "man jadda wajada") tidak mengalahkan kueri yang jelas berbahasa lain
            kata = re.findall(r"\w+", q)
            w_id = 1 - len(self.story_index.unmatched(q, hits)) / len(kata) if kata else 1.0
            w_lain = lain[1].dikenal(q)
            if w_lain > w_id:
                skor = {d: s * max(w_id, 0.0) for d, s in skor.items()}
            for d, h in by_lain.items():
                skor[d] = max(skor.get(d, 0.0), h.score * (w_lain if w_id > w_lain else 1.0))
        # isi buku berbahasa lain tidak ikut dikecilkan bobot bahasa Indonesia di atas: kueri bahasa Inggris
        # tentang sebuah adegan ("stake through the heart") memang dicocokkan ke teks bahasa Inggris
        cerita = set(by_doc) | set(by_lain)
        for d, ih in isi_ln.items():
            sudah = isi_id[d].score if d in isi_id else 0.0
            if d in cerita:
                # teks berbahasa lain sangat panjang: tambahan hanya kalau hampir semua kata kueri ada di satu penggalan
                # dan kata-katanya berdekatan (satu adegan), banyak (empat kata atau lebih), atau ada yang langka
                # (hanya di satu-dua buku, mis. "doubloon"); tiga kata umum
                # yang tersebar di satu halaman novel panjang ("humanity", "fighting", "giant") bukan bukti adegan
                if ih.score >= 0.8 and (ih.dekat or ih.langka or len(ih.kata) >= 4):
                    skor[d] = skor.get(d, 0.0) + 0.2 * max(ih.score - sudah, 0.0) + (0.05 if ih.dekat else 0.0)
            else:
                skor[d] = max(skor.get(d, 0.0), _skor_isi(ih))
        isi_hits = dict(isi_id)
        for d, ih in isi_ln.items():
            if d not in isi_hits or ih.score > isi_hits[d].score:
                isi_hits[d] = ih
        puncak = max(skor.values(), default=0.0)
        # buku yang hanya cocok dari isinya perlu cakupan >= 0,8 (hampir semua kata kueri ada di satu penggalan)
        # dan minimal dua kata kueri: satu kata saja ("hantu", "pirates") ada di banyak penggalan buku mana pun
        isi_hits = {d: ih for d, ih in isi_hits.items()
                    if d in cerita or (ih.score >= 0.8 and (len(ih.kata) >= 2 or ih.unik) and skor[d] >= 0.5 * puncak
                                       and (ih.dekat or ih.langka or len(ih.kata) >= 4 or d in isi_id))}
        skor = {d: v for d, v in skor.items() if d in cerita or d in isi_hits}
        order = sorted((d for d in skor if d in by_doc or d in isi_hits or d in by_lain), key=lambda d: -skor[d])
        if order:
            # Aturan yang sama dengan indeks bahasa Indonesia, kini untuk hasil gabungan semua indeks:
            # buang hasil yang jauh lebih lemah dari hasil teratas, dan hasil yang hanya cocok satu kata
            # padahal hasil teratas cocok beberapa kata. Contoh: "humanity fighting giants" -> Attack on Titan
            # saja, tanpa buku yang kebetulan memuat "humanity" atau "fighting".
            def cak_cerita(d: int) -> int:
                h, hl = by_doc.get(d), by_lain.get(d)
                return max(h.cakupan if h else 0, len(hl.cocok) if hl else 0)

            def cak_isi(d: int) -> int:
                ih = isi_hits.get(d)
                return len(ih.kata) if ih else 0

            def cakupan(d: int) -> int:
                return max(cak_cerita(d), cak_isi(d))
            puncak, top_cak = skor[order[0]], cakupan(order[0])
            # bila hasil teratas hanya cocok sebagai satu frasa utuh (mis. kueri bahasa Tionghoa/Jepang tanpa spasi),
            # tidak ada hitungan kata untuk menyaring: pakai batas skor yang sedikit lebih ketat
            rasio = RASIO_GABUNG if top_cak >= 2 else 0.6
            # Bukti dari isi buku saja harus memuat paling tidak sebanyak kata kueri yang dimuat hasil teratas:
            # novel panjang hampir pasti memuat dua kata umum ("humanity", "fighting") di satu halaman, dan itu
            # bukan bukti bahwa adegannya cocok. Bukti dari cerita/sinopsis cukup dua kata.
            order = [d for d in order if d == order[0] or (
                skor[d] >= rasio * puncak and not (top_cak >= 2 and cakupan(d) <= 1)
                and (top_cak < 2 or cak_cerita(d) >= 2 or cak_isi(d) >= top_cak))]
        metode = "leksikal"
        if self.semantic:
            # model e5 memberi cosine tinggi untuk hampir semua teks, jadi hanya yang sangat mirip ikut dihitung
            sem = [d for d, s in self.semantic.search(q, top_k=10) if s >= 0.8]
            if order and cakupan(order[0]) >= 2:
                # hasil leksikal teratas sudah cocok beberapa kata kueri: model semantik hanya boleh menyusun ulang,
                # bukan menambah buku yang tidak memuat kata kueri sama sekali
                sem = [d for d in sem if d in order]
            order = [d for d, _ in rrf([order, sem])]
            metode = "hibrida"
        results = []
        for d in order:
            b = self.books[d]
            if jenis and b["jenis"] != jenis:
                continue
            h, ih, hl = by_doc.get(d), isi_hits.get(d), by_lain.get(d)
            if hl and (not h or hl.score >= h.score):
                cocok, frasa = hl.cocok, []          # kata yang cocok ditunjukkan dalam bahasa kueri
            else:
                cocok, frasa = (h.cocok, h.frasa) if h else ([], [])
            row = {**b, "skor": round(skor.get(d, 0.0), 4), "cocok": cocok, "frasa": frasa}
            if ih:
                row["isi"] = {"bab": ih.bab, "kutipan": ih.kutipan, "cocok": ih.cocok,
                              "jenis": "alur" if ih.bab == LABEL_ALUR else "teks"}
            results.append(row)
            if len(results) >= limit:
                break
        tertutup = {t for ih in isi_hits.values() for t in ih.kata}
        tak_cocok = [w for w in self.story_index.unmatched(q, hits)
                     if self.isi.stem(w) not in tertutup and self.isi_alur.stem(w) not in tertutup
                     and not any(ix.stem(w) in tertutup for ix in self.isi_lain.values())]
        if lain:
            # kata yang tidak dikenal di indeks bahasa kueri maupun indeks bahasa Indonesia
            tak = {w.lower() for w in tak_cocok}
            tak_cocok = [w for w in tak_lain if w.lower() in tak]
        return {"query": q, "metode": metode, "total": len(results), "results": results,
                "tak_cocok": tak_cocok,
                "isi_diindeks": len(self.isi.buku | {d for ix in self.isi_lain.values() for d in ix.buku})}

    # ---------- rekomendasi ----------
    def _sim_story(self, book_id: int) -> dict[int, tuple[float, list[str]]]:
        if book_id not in self._story_sim:
            d = self.pos[book_id]
            self._story_sim[book_id] = {self.books[e]["id"]: (cos, words)
                                        for e, cos, words in self.story_index.similar(d)}
        return self._story_sim[book_id]

    def pair_score(self, a: dict, b: dict) -> tuple[float, str]:
        """Seberapa cocok buku b untuk pembaca yang menyukai buku a, beserta alasan utamanya."""
        return self._pair(a, b)[:2]

    def _pair(self, a: dict, b: dict) -> tuple[float, str, dict | None]:
        """Skor, alasan (bahasa Indonesia), dan alasan sebagai templat {k, v} untuk diterjemahkan di browser.
        Nilai v yang berupa nama genre/suasana ikut diterjemahkan; judul seri dan nama penulis tidak."""
        parts: list[tuple[float, str, dict | None]] = []
        if a["seri_slug"] and a["seri_slug"] == b["seri_slug"]:
            nxt = (a["nomor_seri"] or 0) + 1 == (b["nomor_seri"] or 0)
            parts.append((2.0 if nxt else 1.5, f"Jilid {b['nomor_seri']} dari seri {b['seri']}" if b["nomor_seri"]
                          else f"Seri yang sama: {b['seri']}",
                          {"k": "Jilid {n} dari seri {seri}", "v": {"n": b["nomor_seri"], "seri": [b["seri"]]}}
                          if b["nomor_seri"] else {"k": "Seri yang sama: {seri}", "v": {"seri": [b["seri"]]}}))
        same_authors = [p["nama"] for p in b["penulis"] if p["slug"] in {x["slug"] for x in a["penulis"]}]
        if same_authors and same_authors[0] == TIM_BOOKSHELF:
            # "Tim Bookshelf" adalah label buku contoh, bukan gaya satu penulis: bobotnya kecil
            parts.append((0.08, "Sama-sama karya Tim Bookshelf", {"k": "Sama-sama karya Tim Bookshelf", "v": {}}))
        elif same_authors:
            parts.append((0.35, f"Penulis yang sama: {same_authors[0]}",
                          {"k": "Penulis yang sama: {nama}", "v": {"nama": [same_authors[0]]}}))
        ga = {a["genre"], *a["genre_tambahan"]}
        if a["genre"] == b["genre"]:
            parts.append((0.25, f"Sama-sama {b['genre'].lower()}", {"k": "Genre yang sama: {genre}", "v": {"genre": b["genre"]}}))
        elif ga & {b["genre"], *b["genre_tambahan"]}:
            g = sorted(ga & {b["genre"], *b["genre_tambahan"]})[0]
            parts.append((0.12, f"Ada unsur {g.lower()}", {"k": "Ada unsur {genre}", "v": {"genre": g}}))
        mood = [m for m in b["suasana"] if m in a["suasana"]]
        if mood:
            parts.append((min(0.16, 0.08 * len(mood)), f"Suasananya juga {mood[0].lower()}",
                          {"k": "Suasananya juga {suasana}", "v": {"suasana": mood[0]}}))
        cos, words = self._sim_story(a["id"]).get(b["id"], (0.0, []))
        if cos > 0.02:
            # kemiripan kecil tetap menambah skor, tapi baru dijadikan alasan bila cukup kuat
            label = "Ceritanya mirip" + (f": {', '.join(words[:2])}" if words else "") if cos >= 0.1 else ""
            rt = ({"k": "Ceritanya mirip: {kata}", "v": {"kata": [", ".join(words[:2])]}} if words
                  else {"k": "Ceritanya mirip", "v": {}})
            parts.append((1.5 * cos, label, rt if label else None))
        if a["jenis"] == b["jenis"]:
            parts.append((0.03, "", None))
        score = sum(p[0] for p in parts)
        best = max((p for p in parts if p[1]), default=(0, "", None), key=lambda x: x[0])
        return score, best[1], best[2]

    def similar_books(self, book_id: int, limit: int = 6) -> list[dict]:
        a = self.by_id.get(book_id)
        if not a:
            return []
        rows = []
        for b in self.books:
            if b["id"] == book_id:
                continue
            score, reason, rt = self._pair(a, b)
            if score >= 0.15 and reason:
                rows.append((score, b, reason, rt))
        rows.sort(key=lambda x: (-x[0], x[1]["judul"]))
        return [{**b, "skor": round(s, 3), "alasan": r, "alasan_t": rt} for s, b, r, rt in rows[:limit]]

    def recommend(self, suka: dict[int, float], kecuali: set[int] = frozenset(), jenis: str | None = None,
                  suasana: str | None = None, limit: int = 12) -> list[dict]:
        """Rekomendasi dari buku yang disukai (id -> bobot). Buku di `kecuali` tidak ikut disarankan."""
        liked = [(self.by_id[i], w) for i, w in suka.items() if i in self.by_id]
        if not liked:
            return []
        skip = set(kecuali) | set(suka)
        scored = []
        for b in self.books:
            if b["id"] in skip or (jenis and b["jenis"] != jenis) or (suasana and suasana not in b["suasana"]):
                continue
            total, best = 0.0, (0.0, None, "", None)
            for a, w in liked:
                s, reason, rt = self._pair(a, b)
                total += w * s
                if w * s > best[0] and reason:
                    best = (w * s, a, reason, rt)
            if total >= 0.2 and best[1]:
                scored.append((total, b, best[1], best[2], best[3]))
        scored.sort(key=lambda x: (-x[0], x[1]["judul"]))
        return [{**b, "skor": round(s, 3), "karena": {"id": a["id"], "judul": a["judul"]}, "alasan": r, "alasan_t": rt}
                for s, b, a, r, rt in scored[:limit]]

    def suggest(self, q: str) -> dict:
        q = (q or "").strip()
        if not q:
            return {"query": q, "judul": [], "penulis": []}
        judul = []
        for h in self.title_index.search(q, top_k=5):
            b = self.books[h.doc]
            judul.append({"id": b["id"], "judul": b["judul"], "pengarang": b["pengarang"],
                          "jenis": b["jenis"], "warna": b["warna"], "sampul": b["sampul"]})
        return {"query": q, "judul": judul, "penulis": self.search_authors(q, limit=2)}

    def author(self, slug: str) -> dict | None:
        a = next((a for a in self.authors if a["slug"] == slug), None)
        if not a:
            return None
        return {"nama": a["nama"], "slug": a["slug"], "jumlah_buku": a["jumlah_buku"],
                "buku": self.list_books(penulis=slug)}

    # ---------- seri & pembaca ----------
    def series(self, slug: str) -> dict | None:
        rows = self.series_of.get(slug)
        if not rows:
            return None
        first = rows[0]
        return {"nama": first["seri"], "slug": slug, "jenis": first["jenis"],
                "penulis": first["penulis"], "genre": first["genre"],
                "jumlah": len(rows), "bisa_dibaca": sum(b["bisa_dibaca"] for b in rows), "buku": rows}

    def file_path(self, book_id: int):
        """Path berkas kalau buku boleh dibaca; None kalau tidak."""
        b = self.by_id.get(book_id)
        path = self.files.get(book_id)
        if not b or not b["bisa_dibaca"] or not path:
            return None
        path = path.resolve()
        if EBOOK_DIR.resolve() not in path.parents or not path.is_file():
            return None
        return path

    def neighbours_in_series(self, book_id: int) -> tuple[dict | None, dict | None]:
        b = self.by_id.get(book_id)
        if not b or not b["seri_slug"]:
            return None, None
        rows = self.series_of[b["seri_slug"]]
        i = next(i for i, r in enumerate(rows) if r["id"] == book_id)
        return (rows[i - 1] if i > 0 else None), (rows[i + 1] if i + 1 < len(rows) else None)


GENRE_SET = set(GENRE_NAMES)
