"""Create a SYNTHETIC demo database so the dashboard layout can be previewed.

The numbers are random and mean nothing. Use the real Airtel database for any
analysis. Usage: python tools/make_demo_db.py   (writes data/demo_airtel.db)
"""
import random
import sqlite3
from pathlib import Path

random.seed(7)
out = Path(__file__).resolve().parent.parent / "data" / "demo_airtel.db"
out.parent.mkdir(exist_ok=True)
out.unlink(missing_ok=True)
circles = {"North": ["Delhi", "Punjab", "UP West"], "South": ["Karnataka", "Tamil Nadu", "Kerala"],
           "West": ["Mumbai", "Gujarat", "Maharashtra"], "East": ["Kolkata", "Bihar", "Odisha"]}
rows = []
for i in range(12000):
    region = random.choice(list(circles))
    circle = random.choice(circles[region])
    tenure = random.randint(1, 60)
    ctype = random.choice(["Prepaid", "Postpaid"])
    p = 0.30 if tenure < 12 else 0.22 if tenure < 24 else 0.14
    p += 0.03 if ctype == "Prepaid" else 0
    churned = random.random() < p
    cdate = f"2025-{random.randint(1, 6):02d}-{random.randint(1, 28):02d}" if churned else None
    rows.append((i, region, circle, ctype, tenure, "Churned" if churned else "Active", cdate,
                 random.choice([0, 0, 0, 1, 2])))
c = sqlite3.connect(out)
c.execute("""CREATE TABLE subscribers(subscriber_id INTEGER, region TEXT, circle TEXT, connection_type TEXT,
             tenure_months INTEGER, status TEXT, churn_date TEXT, open_ticket_count INTEGER)""")
c.executemany("INSERT INTO subscribers VALUES (?,?,?,?,?,?,?,?)", rows)
c.commit()
print("wrote", out)
