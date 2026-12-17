import sqlite3
conn = sqlite3.connect("registry.db")
conn.executescript(open("griphiberia_registry_schema.sql" , encoding="utf-8").read())

for row in conn.execute("SELECT * FROM pillars"):
    print(row)
