"""Each library belongs to a random guest ID or authenticated account."""

import os
import secrets
from pathlib import Path
from datetime import datetime, timezone
from flask import session, abort
from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column,
    Integer,
    String,
    LargeBinary,
    JSON,
    select,
    insert,
    delete,
    update,
)
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

folder = Path(__file__).resolve().parent / "instance"
folder.mkdir(exist_ok=True)
engine = create_engine(
    os.getenv("DATABASE_URL", f"sqlite:///{folder}/music.db"), pool_pre_ping=True
)
meta = MetaData()
users = Table(
    "artists",
    meta,
    Column("username", String(80), primary_key=True),
    Column("password", String(512), nullable=False),
    Column("uid", String(64), unique=True),
)
songs = Table(
    "recordings",
    meta,
    Column("id", Integer, primary_key=True),
    Column("uid", String(64), index=True),
    Column("title", String(200)),
    Column("mime", String(40)),
    Column("body", LargeBinary),
    Column("report", JSON),
    Column("created", String(30)),
)
meta.create_all(engine)


def owner():
    if "uid" not in session:
        session["uid"] = secrets.token_hex(24)
    return session["uid"]


def authenticate(action, data):
    if action == "logout":
        session.clear()
        return {}
    name = str(data.get("name", "")).strip().casefold()
    password = str(data.get("password", ""))
    if not name or len(name) > 80 or not 10 <= len(password) <= 256:
        abort(400)
    with engine.begin() as db:
        if action == "register":
            uid = secrets.token_hex(24)
            try:
                db.execute(
                    insert(users).values(
                        username=name,
                        password=generate_password_hash(password),
                        uid=uid,
                    )
                )
            except IntegrityError:
                abort(409)
            if not session.get("name"):
                db.execute(update(songs).where(songs.c.uid == owner()).values(uid=uid))
        elif action == "login":
            row = db.execute(select(users).where(users.c.username == name)).first()
            if not row or not check_password_hash(row.password, password):
                abort(401)
            uid = row.uid
        else:
            abort(404)
    session.clear()
    session.update(name=name, uid=uid)
    return {"name": name}


def store(title, mime, raw, report):
    with engine.begin() as db:
        return db.execute(
            insert(songs).values(
                uid=owner(),
                title=title,
                mime=mime,
                body=raw,
                report=report,
                created=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            )
        ).inserted_primary_key[0]


def listing():
    with engine.connect() as db:
        rows = db.execute(
            select(songs.c.id, songs.c.title, songs.c.created, songs.c.report)
            .where(songs.c.uid == owner())
            .order_by(songs.c.id.desc())
        )
        return [
            dict(
                id=r.id,
                title=r.title,
                created=r.created,
                metrics=r.report["metrics"],
                artist=r.report["artist"],
            )
            for r in rows
        ]


def get(key, remove=False, body=False):
    where = (songs.c.uid == owner()) & (songs.c.id == key)
    with engine.begin() as db:
        if remove:
            if not db.execute(delete(songs).where(where)).rowcount:
                abort(404)
            return {}
        cols = [songs.c.body, songs.c.mime] if body else [songs.c.title, songs.c.report]
        r = db.execute(select(*cols).where(where)).first()
        if not r:
            abort(404)
        return r
