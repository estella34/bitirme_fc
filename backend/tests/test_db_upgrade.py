"""Eski veritabanının veri kaybetmeden güncellenmesi (Jetson'daki kurulu sistem için)."""

from sqlalchemy import create_engine, inspect, text

from envanter.db import Base, make_engine, upgrade_schema


def test_missing_columns_are_added_in_place(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'eski.db'}")
    from envanter import models  # noqa: F401

    Base.metadata.create_all(engine)
    # 0.1.0 şeması: observations tablosunda reviewed_by yoktu.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE observations DROP COLUMN reviewed_by"))
        conn.execute(
            text(
                "INSERT INTO warehouses (code, name, width_m, length_m) VALUES ('X', 'Eski', 1, 1)"
            )
        )
    assert "reviewed_by" not in {c["name"] for c in inspect(engine).get_columns("observations")}

    assert upgrade_schema(engine) == ["observations.reviewed_by"]
    assert upgrade_schema(engine) == []  # ikinci çalıştırma bir şey yapmaz
    assert "reviewed_by" in {c["name"] for c in inspect(engine).get_columns("observations")}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT name FROM warehouses")).scalar() == "Eski"  # veri duruyor


def test_upgrade_tolerates_empty_database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'bos.db'}")
    assert upgrade_schema(engine) == []
