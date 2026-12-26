import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from pymongo import MongoClient

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
SPACE = "repair_test" if os.getenv("REPAIR_TEST") == "1" else "repair_demo"
if SPACE == "repair_demo" and os.getenv("REPAIR_TRACE_SANDBOX") == "1":
    SPACE = "repair_trace"
logs = MongoClient("mongodb://127.0.0.1:57017", serverSelectionTimeoutMS=3500)[
    SPACE
].calls


def tomorrow():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)


def connect():
    return psycopg.connect(
        host="127.0.0.1",
        port=55432,
        user="repair",
        password=os.getenv("PG_PASSWORD", ""),
        dbname="postgres",
        options=f"-c search_path={SPACE}",
        row_factory=dict_row,
    )


def seed():
    names = (
        "Anita Vikram Zoya Raj Deepa Rahul Priya Imran Mira Kunal Asha Dev Ritu Kabir"
    )
    with connect() as db:
        db.execute(f"DROP SCHEMA IF EXISTS {SPACE} CASCADE")
        db.execute(f"CREATE SCHEMA {SPACE}")
        db.execute((ROOT / "schema.sql").read_text())
        db.execute("INSERT INTO technicians VALUES(1,'Isha'),(2,'Manoj'),(3,'Sameer')")
        for i, name in enumerate(names.split(), 1):
            db.execute("INSERT INTO customers VALUES(%s,%s)", (i, name))
            db.execute(
                "INSERT INTO visits(id,customer,appliance,status) VALUES(%s,%s,%s,%s)",
                (
                    i,
                    i,
                    ["Fridge", "AC", "Washer", "Oven"][(i - 1) % 4],
                    "held" if i <= 10 else "waiting",
                ),
            )
            if i <= 10:
                db.execute(
                    "INSERT INTO schedule VALUES(%s,%s,%s,%s)",
                    (tomorrow(), (i - 1) % 3 + 1, [9, 11, 14, 16][(i - 1) // 3], i),
                )
            else:
                db.execute(
                    "INSERT INTO waiting VALUES(%s,%s)", (i, [9, 11, 14, 16][i - 11])
                )
    logs.delete_many({})


def mirror(row):
    doc = dict(row["result"], _id=str(row["event"]), at=row["at"].isoformat())
    logs.replace_one({"_id": doc["_id"]}, doc, upsert=True)
    return doc


def reconcile():
    with connect() as db:
        for row in db.execute("SELECT * FROM responses"):
            mirror(row)
