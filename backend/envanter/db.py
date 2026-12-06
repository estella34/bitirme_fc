from collections.abc import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False} if is_sqlite else {},
    )
    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            # WAL: okuma (arayüz) ve yazma (tarama hattı) birbirini kilitlemez.
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


engine = make_engine(get_settings().db_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Var olan tablolara sonradan eklenen sütunlar. `create_all` yeni tabloları kurar ama eski bir
# veritabanındaki tabloya sütun eklemez; Jetson'daki veri silinmeden güncellenebilsin diye
# eksik sütunlar burada eklenir. (Yeni sütun eklerken buraya da yazın; hepsi NULL olabilmeli.)
_ADDED_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "observations": [
        ("reviewed_by", "VARCHAR(64)"),
        ("ignored", "JSON"),
        ("counts", "JSON"),
        ("count_diff", "JSON"),
    ],
    "code_reads": [("along_m", "FLOAT"), ("height_m", "FLOAT")],
    "captures": [("location_source", "VARCHAR(16)")],
    "racks": [("base_height_m", "FLOAT"), ("label_min_m", "FLOAT"), ("label_max_m", "FLOAT")],
}


def upgrade_schema(target: Engine) -> list[str]:
    """Eksik sütunları ekler; eklenenleri `tablo.sütun` olarak döndürür."""
    added: list[str] = []
    insp = inspect(target)
    with target.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if not insp.has_table(table):
                continue
            have = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in columns:
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
                    added.append(f"{table}.{name}")
    return added


def init_db() -> None:
    from . import models  # noqa: F401  (tabloları kaydeder)

    Base.metadata.create_all(engine)
    upgrade_schema(engine)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
