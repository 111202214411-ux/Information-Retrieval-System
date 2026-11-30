from app.ir.ir import IRIndex, stem
from app.services.author_index import AuthorIndex, normalize_name

TITLES = ["Laskar Pelangi", "Sang Pemimpi", "Bumi", "Bumi Manusia", "Hujan", "Bulan",
          "Perahu Kertas", "Si Buta dari Gua Hantu", "Negeri 5 Menara"]


def test_stemming_kata_berimbuhan():
    ix = IRIndex(TITLES)
    assert stem("pemimpi", ix.dictionary) == "mimpi"
    assert stem("bermimpi", ix.dictionary) == "mimpi"
    assert stem("menceritakan", ix.dictionary) == "cerita"
    assert stem("hujannya", ix.dictionary) == "hujan"


def test_vsm_mengurutkan_dengan_cosine():
    ix = IRIndex(TITLES)
    hits = ix.search("bumi manusia")
    assert TITLES[hits[0].doc] == "Bumi Manusia"
    assert hits[0].score > hits[1].score


def test_bentuk_kata_berbeda_tetap_ketemu():
    ix = IRIndex(TITLES)
    assert TITLES[ix.search("mimpi")[0].doc] == "Sang Pemimpi"


def test_potongan_kata_bertingkat():
    ix = IRIndex(TITLES)
    first = [TITLES[h.doc] for h in ix.search("bu")]
    assert set(first[:3]) == {"Bumi", "Bumi Manusia", "Bulan"}       # awal judul
    assert "Si Buta dari Gua Hantu" in first                          # awal kata
    assert TITLES[ix.search("nara")[0].doc] == "Negeri 5 Menara"      # di dalam kata


def test_nama_penulis_ejaan_lama_dan_salah_ketik():
    a = AuthorIndex(["Pramoedya Ananta Toer", "Sapardi Djoko Damono", "Andrea Hirata"])
    assert a.names[a.search("pramudya")[0].key] == "Pramoedya Ananta Toer"
    assert a.names[a.search("joko")[0].key] == "Sapardi Djoko Damono"
    assert a.names[a.search("hirta")[0].key] == "Andrea Hirata"
    assert normalize_name("Marah Roesli") == normalize_name("Marah Rusli")
