"""Create a synthetic demo database for dashboard previews."""
import random
import sqlite3
from pathlib import Path


def create_demo_db(out: Path) -> Path:
    """Write deterministic, synthetic subscribers to ``out`` and return its path."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    rng = random.Random(7)
    circles = {
        "North": ["Delhi", "Punjab", "UP West"],
        "South": ["Karnataka", "Tamil Nadu", "Kerala"],
        "West": ["Mumbai", "Gujarat", "Maharashtra"],
        "East": ["Kolkata", "Bihar", "Odisha"],
    }
    rows = []
    for i in range(12000):
        region = rng.choice(list(circles))
        circle = rng.choice(circles[region])
        tenure = rng.randint(1, 60)
        ctype = rng.choice(["Prepaid", "Postpaid"])
        churn_probability = 0.30 if tenure < 12 else 0.22 if tenure < 24 else 0.14
        churn_probability += 0.03 if ctype == "Prepaid" else 0
        churned = rng.random() < churn_probability
        churn_date = (
            f"2025-{rng.randint(1, 6):02d}-{rng.randint(1, 28):02d}"
            if churned else None
        )
        rows.append((
            i, region, circle, ctype, tenure,
            "Churned" if churned else "Active", churn_date,
            rng.choice([0, 0, 0, 1, 2]),
        ))

    connection = sqlite3.connect(out)
    try:
        with connection:
            connection.execute("""CREATE TABLE subscribers(
                subscriber_id INTEGER, region TEXT, circle TEXT, connection_type TEXT,
                tenure_months INTEGER, status TEXT, churn_date TEXT, open_ticket_count INTEGER
            )""")
            connection.executemany("INSERT INTO subscribers VALUES (?,?,?,?,?,?,?,?)", rows)
    finally:
        connection.close()
    return out


if __name__ == "__main__":
    output = Path(__file__).resolve().parent.parent / "data" / "demo_airtel.db"
    print("wrote", create_demo_db(output))
