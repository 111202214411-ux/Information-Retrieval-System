from sqlmodel import Session, SQLModel, create_engine

from .config import DB_PATH

DB_PATH.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})


def init_db(eng=None) -> None:
    from . import models  # noqa: F401  (mendaftarkan tabel)
    eng = eng or engine
    SQLModel.metadata.create_all(eng)
    migrate(eng)


# Kolom yang ditambahkan setelah tahap 1/2. create_all() tidak mengubah tabel yang sudah ada,
# jadi database lama dilengkapi dengan ALTER TABLE.
_NEW_COLUMNS = {
    "book": [("suasana", "VARCHAR"), ("peringatan", "VARCHAR"), ("sumber", "VARCHAR NOT NULL DEFAULT 'json'"),
             ("keterangan_sampul", "VARCHAR"), ("keterangan_isi", "VARCHAR"),
             ("tidak_lengkap", "BOOLEAN NOT NULL DEFAULT 0"), ("subgenre", "VARCHAR"),
             ("bahasa", "VARCHAR NOT NULL DEFAULT 'id'")],
    "user": [("pemulihan_hash", "VARCHAR"), ("pemulihan_sampai", "FLOAT"), ("avatar", "VARCHAR"), ("warna", "VARCHAR"), ("bahasa", "VARCHAR"),
             ("email", "VARCHAR"), ("email_tunda", "VARCHAR"), ("surel_kode_hash", "VARCHAR"),
             ("surel_kode_sampai", "FLOAT"), ("surel_kode_untuk", "VARCHAR")],
}


def migrate(eng) -> list[str]:
    added = []
    with eng.begin() as conn:
        for table, cols in _NEW_COLUMNS.items():
            have = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, decl in cols:
                if have and name not in have:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
                    added.append(f"{table}.{name}")
        # genre yang berganti nama
        from .config import GENRE_LAMA
        tabel = {row[0] for row in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")}
        for lama, baru in GENRE_LAMA.items():
            for t in ("book", "book_genre"):
                if t in tabel:
                    conn.exec_driver_sql(f"UPDATE {t} SET genre = ? WHERE genre = ?", (baru, lama))
    return added


def get_session():
    with Session(engine) as session:
        yield session
