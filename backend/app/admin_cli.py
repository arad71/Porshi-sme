"""Manage platform admin accounts from the server's command line (never from the web).

  docker compose exec api python -m app.admin_cli create            # asks for name, phone, password
  docker compose exec api python -m app.admin_cli list
  docker compose exec api python -m app.admin_cli disable 01XXXXXXXXX
  docker compose exec api python -m app.admin_cli enable 01XXXXXXXXX
  docker compose exec api python -m app.admin_cli password 01XXXXXXXXX
"""
import getpass
import sys

from sqlalchemy import select

from .database import SessionLocal
from .models import PlatformAdmin
from .routers.auth import normalize_phone
from .security import hash_password


def _ask_password() -> str:
    while True:
        pw = getpass.getpass("Password (10+ characters): ")
        if len(pw) < 10:
            print("Too short.")
            continue
        if pw != getpass.getpass("Again: "):
            print("Didn't match.")
            continue
        return pw


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "help"
    with SessionLocal() as db:
        if cmd == "create":
            name = input("Name: ").strip()
            phone = normalize_phone(input("Mobile number (login): "))
            if not name or len(phone) != 11:
                print("Need a name and an 11-digit mobile number.")
                return 1
            if db.scalar(select(PlatformAdmin).where(PlatformAdmin.phone == phone)):
                print("An admin with this number already exists.")
                return 1
            db.add(PlatformAdmin(name=name, phone=phone, password_hash=hash_password(_ask_password()), active=True))
            db.commit()
            print(f"Admin {name} ({phone}) created. Log in at https://<your domain>/admin/")
            return 0
        if cmd == "list":
            for a in db.scalars(select(PlatformAdmin).order_by(PlatformAdmin.id)):
                print(f"{a.id:4}  {a.phone}  {'active  ' if a.active else 'disabled'}  {a.name}")
            return 0
        if cmd in ("disable", "enable", "password") and len(argv) == 2:
            a = db.scalar(select(PlatformAdmin).where(PlatformAdmin.phone == normalize_phone(argv[1])))
            if not a:
                print("No admin with that number.")
                return 1
            if cmd == "password":
                a.password_hash = hash_password(_ask_password())
            else:
                a.active = cmd == "enable"
            a.token_version = (a.token_version or 0) + 1  # signs out their open sessions
            db.commit()
            print("Done.")
            return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
