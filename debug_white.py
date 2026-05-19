import sqlite3

conn = sqlite3.connect("outputs/events.db")

print("=== Searching for white in objects_json ===")
rows = conn.execute(
    "SELECT frame_id, timestamp, location_label, objects_json FROM events WHERE LOWER(objects_json) LIKE '%white%' LIMIT 10"
).fetchall()
for r in rows:
    print(r)

print(f"\nTotal white matches: {len(rows)}")

print("\n=== Sample objects_json (first 5 rows) ===")
rows2 = conn.execute(
    "SELECT frame_id, objects_json FROM events LIMIT 5"
).fetchall()
for r in rows2:
    print(r)

conn.close()
