"""Komut satırı: `depogoz serve`, `depogoz create-admin`, `depogoz reset-password` ..."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path


def _password(prompt: str = "Parola") -> str:
    first = getpass.getpass(f"{prompt}: ")
    if first != getpass.getpass(f"{prompt} (yeniden): "):
        sys.exit("Parolalar eşleşmiyor.")
    return first


def _create_admin(username: str, full_name: str, password: str | None) -> None:
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import Role, User
    from .security import canonical_username, hash_password, password_problem
    from .services.audit import audit
    from .services.settings_store import store

    init_db()
    username = canonical_username(username)
    password = password or _password()
    problem = password_problem(password, username, store.security.password_min_length)
    if problem:
        sys.exit(problem)
    with SessionLocal() as session:
        if session.scalar(select(User.id).where(User.username == username)) is not None:
            sys.exit(
                f"'{username}' zaten var. Parolayı değiştirmek için: depogoz reset-password {username}"
            )
        session.add(
            User(
                username=username,
                full_name=full_name,
                role=Role.ADMIN,
                password_hash=hash_password(password),
            )
        )
        session.commit()
    audit("komut satırı", "user.created", username, {"role": "admin"})
    print(f"Yönetici oluşturuldu: {username}")


def _reset_password(username: str, password: str | None) -> None:
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import AuthSession, User
    from .security import canonical_username, hash_password, password_problem
    from .services.audit import audit
    from .services.settings_store import store

    init_db()
    username = canonical_username(username)
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.username == username))
        if user is None:
            sys.exit(f"Kullanıcı bulunamadı: {username}")
        password = password or _password("Yeni parola")
        problem = password_problem(password, username, store.security.password_min_length)
        if problem:
            sys.exit(problem)
        user.password_hash = hash_password(password)
        user.is_active = True
        user.must_change_password = False
        for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
            session.delete(row)
        session.commit()
    audit("komut satırı", "user.password_reset", username)
    print(f"Parola değiştirildi, açık oturumlar kapatıldı: {username}")


def _list_users() -> None:
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import User

    init_db()
    with SessionLocal() as session:
        users = session.scalars(select(User).order_by(User.username)).all()
    if not users:
        print(
            "Kullanıcı yok. İlk yönetici: tarayıcıda ilk kurulum ekranı ya da `depogoz create-admin`."
        )
    for u in users:
        print(
            f"{u.username:<20} {u.role:<9} {'etkin' if u.is_active else 'devre dışı':<11} {u.full_name}"
        )


def _pi_kapat(only_on_poweroff: bool, listen_s: float) -> None:
    from .db import init_db
    from .services.pi_kapat import shutdown_all, system_powering_off

    if only_on_poweroff and not system_powering_off():
        print("Sistem kapanmıyor (yeniden başlatma ya da servis durdurma): Pi'ler kapatılmadı.")
        return
    init_db()
    results = shutdown_all(listen_s=listen_s)
    if not results:
        print("Kapatılacak kamera Pi'si bulunamadı (ayarda adres yok, ağda duyuru gelmedi).")
    for target, ok, msg in results:
        print(f"{target.cam_id:<8} {target.url:<28} {'tamam' if ok else 'HATA':<6} {msg}")


def _doctor(url: str, listen_s: float, as_json: bool) -> None:
    import json
    import warnings

    from .services import doctor

    warnings.filterwarnings("ignore")  # verify=False uyarısı (kendinden imzalı HTTPS)
    checks = doctor.run_all(url=url, listen_s=listen_s)
    if as_json:
        print(json.dumps(doctor.as_json(checks), ensure_ascii=False, indent=2))
    else:
        print(doctor.render(checks))
    if any(c.level == "fail" for c in checks):
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(prog="depogoz", description="DepoGöz depo envanter sistemi")
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve = sub.add_parser("serve", help="API + arayüz sunucusunu başlat")
    serve.add_argument("--host", default="0.0.0.0", help="Jetson'da ağdan erişim için 0.0.0.0")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument(
        "--reload", action="store_true", help="geliştirme: kod değişince yeniden yükle"
    )
    mode = serve.add_mutually_exclusive_group()
    mode.add_argument(
        "--sim", action="store_true", help="simülasyonu zorla (sanal robot ve kameralar)"
    )
    mode.add_argument("--real", action="store_true", help="gerçek donanımı zorla")
    serve.add_argument(
        "--ssl-certfile", help="HTTPS için sertifika (tarayıcıdaki oyun kolu HTTPS ister)"
    )
    serve.add_argument("--ssl-keyfile", help="HTTPS için özel anahtar")

    sub.add_parser("demo-world", help="Demo deposunu veritabanına ekle")

    admin = sub.add_parser("create-admin", help="Yönetici hesabı oluştur")
    admin.add_argument("username")
    admin.add_argument("--name", default="", help="ad soyad")
    admin.add_argument("--password", help="verilmezse sorulur (önerilen)")

    reset = sub.add_parser("reset-password", help="Bir kullanıcının parolasını değiştir")
    reset.add_argument("username")
    reset.add_argument("--password", help="verilmezse sorulur (önerilen)")

    sub.add_parser("users", help="Kullanıcıları listele")
    sub.add_parser("robot-bilgi", help="Ölçüleri, kalibrasyonu ve ayarları JSON olarak yaz")
    oynat = sub.add_parser("oynat", help="Bir video çekimini arayüzde yeniden oynat")
    oynat.add_argument("klasor", type=Path, help="indirilmiş çekim klasörü")
    oynat.add_argument("--port", type=int, default=8030)
    sub.add_parser("ports", help="Takılı USB seri aygıtları listele (sürüş kartı, LiDAR)")

    doc = sub.add_parser(
        "doctor",
        help="Robotu denetle: servis, disk, veritabanı, sürüş kartı, LiDAR, RealSense, Pi'ler",
    )
    doc.add_argument("--url", default="http://127.0.0.1:8000", help="sunucunun adresi")
    doc.add_argument("--dinle", type=float, default=4.0, help="Pi duyurularını dinleme süresi, sn")
    doc.add_argument("--json", action="store_true", help="sonucu JSON olarak yaz")

    sheet = sub.add_parser("print-sheet", help="Yazdırılabilir A4 test şablonu oluştur (PDF/PNG)")
    sheet.add_argument(
        "-o", "--output", default="depogoz_test_sayfasi.pdf", help="Çıktı dosya yolu"
    )
    sheet.add_argument("--format", default="PDF", choices=["PDF", "PNG"], help="Dosya biçimi")

    bench = sub.add_parser("benchmark", help="Bozuk/hasarlı QR okuma dayanıklılık testini çalıştır")
    bench.add_argument("--code", default="KL-992104", help="Test edilecek etiket metni")

    pik = sub.add_parser(
        "pi-kapat", help="Ağdaki kamera Pi'lerini düzgünce kapat (Jetson kapanırken çalışır)"
    )
    pik.add_argument(
        "--yalniz-kapanista",
        action="store_true",
        help="Yalnız sistem kapanıyorsa çalış (yeniden başlatmada ve servis durdurmada Pi'lere dokunma)",
    )
    pik.add_argument(
        "--dinle", type=float, default=7.0, help="Ağ duyurularını dinleme süresi, sn (varsayılan 7)"
    )

    args = parser.parse_args()
    if args.cmd == "serve":
        import uvicorn

        if args.sim or args.real:
            os.environ["ENVANTER_SIMULATION"] = "true" if args.sim else "false"
        uvicorn.run(
            "envanter.main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
            ssl_certfile=args.ssl_certfile,
            ssl_keyfile=args.ssl_keyfile,
        )
    elif args.cmd == "robot-bilgi":
        import asyncio
        import json

        from .services.cekim import robot_bilgisi

        print(json.dumps(asyncio.run(robot_bilgisi(None, None)), ensure_ascii=False, indent=1))
    elif args.cmd == "oynat":
        import uvicorn

        from .config import get_settings
        from .oynatici import oynatici_app

        try:
            app = oynatici_app(args.klasor, get_settings().web_dist)
        except FileNotFoundError as e:
            parser.error(str(e))
        print(f"Çekim oynatılıyor: http://localhost:{args.port}  (sayfayı yenileyince başa döner)")
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    elif args.cmd == "demo-world":
        from .db import init_db
        from .services.demo import ensure_demo_world

        init_db()
        print(f"Demo deposu hazır (id={ensure_demo_world()})")
    elif args.cmd == "create-admin":
        _create_admin(args.username, args.name, args.password)
    elif args.cmd == "reset-password":
        _reset_password(args.username, args.password)
    elif args.cmd == "users":
        _list_users()
    elif args.cmd == "ports":
        from .robot.ports import list_ports

        found = list_ports()
        if not found:
            print("USB seri aygıt bulunamadı.")
        for p in found:
            print(f"{p.device:<28} {p.vid:04x}:{p.pid:04x}  {p.hint or '?':<8} {p.description}")
    elif args.cmd == "doctor":
        _doctor(args.url, args.dinle, args.json)
    elif args.cmd == "print-sheet":
        from .services.test_sheet import save_test_sheet

        out = save_test_sheet(args.output, fmt=args.format)
        print(f"Yazdırılabilir test sayfası oluşturuldu: {out.resolve()}")
    elif args.cmd == "benchmark":
        from .services.qr_benchmark import print_benchmark_table, run_benchmark

        print(f"'{args.code}' etiketi için dayanıklılık benchmarkı çalıştırılıyor...")
        results = run_benchmark(sample_text=args.code)
        print_benchmark_table(results)
    elif args.cmd == "pi-kapat":
        _pi_kapat(args.yalniz_kapanista, args.dinle)


if __name__ == "__main__":
    main()
