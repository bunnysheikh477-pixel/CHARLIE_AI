import sqlite3
con =sqlite3.connect("charlie.db")
cursor=con.cursor()
query="CREATE TABLE IF NOT EXISTS sys_command(id integer primary key, name VARCHAR(100), path VARCHAR(1000))"
cursor.execute(query)

# Create contacts table for call feature
query2="CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name VARCHAR(100), phone VARCHAR(20))"
cursor.execute(query)
cursor.execute(query2)
con.commit()
con.close()

print("Database initialized successfully")