import sqlite3
import os

def connect_to_db(db_path, db_name):
    try:
        print(f"Connecting to DB: {os.path.join(db_path, db_name)}")
        con = sqlite3.connect(os.path.join(db_path, db_name), check_same_thread=False)
        return con
    except sqlite3.Error as e:
        print(e)

def create_table(con):
    try:
        cur = con.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY, 
                scanId text NOT NULL, 
                ino INTEGER UNIQUE NOT NULL, 
                mtime INTEGER NOT NULL,
                ctime INTEGER NOT NULL,
                path TEXT NOT NULL
            );""")
        con.commit()
    except sqlite3.Error as e:
        print(e)

def select_all_files(con):
    try:
        cur = con.cursor()
        cur.execute("SELECT * FROM files")
        return cur.fetchall()
    except sqlite3.Error as e:
        print(e)

def insert_file(con, scanid, ino, mtime, ctime, path):
    try:
        cur = con.cursor()
        cur.execute("INSERT INTO files (scanId, ino, mtime, ctime, path) VALUES (?, ?, ?, ?, ?) RETURNING id", (scanid, ino, mtime, ctime, path))
        fileID = cur.fetchone()[0]
        con.commit()
        return fileID
    except sqlite3.Error as e:
        print(e)

def find_file_ino(con, ino):
    try:
        cur = con.cursor()
        cur.execute("SELECT * FROM files WHERE ino=?", (ino,))
        return cur.fetchone()
    except sqlite3.Error as e: 
        print(e)

def update_file_by_ctime(con, id, ctime):
    try:
        cur = con.cursor()
        cur.execute("UPDATE files SET ctime=? WHERE id=?", (ctime, id))
        con.commit()
    except sqlite3.Error as e:
        print(e)

def update_file_scanid_by_id(con, scanid, id):
    try:
        cur = con.cursor()
        cur.execute("UPDATE files SET scanId=? WHERE id=?", (scanid, id))
        con.commit()
    except sqlite3.Error as e:
        print(e)

def delete_file_by_id(con, id):
    try:
        cur = con.cursor()
        cur.execute("DELETE FROM files WHERE id=?", (id,))
        con.commit()
    except sqlite3.Error as e:
        print(e)

def delete_files_by_not_scanid(con, scanid):
    try:
        cur = con.cursor()
        cur.execute("DELETE FROM files WHERE scanId!=?", (scanid,))
        con.commit()
    except sqlite3.Error as e:
        print(e)

def find_files_by_not_scanid(con, scanid):
    try:
        cur = con.cursor()
        cur.execute("SELECT * FROM files WHERE scanId!=?", (scanid,))
        return cur.fetchall()
    except sqlite3.Error as e:
        print(e)

def find_files_by_scanid(con, scanid):
    try:
        cur = con.cursor()
        cur.execute("SELECT * FROM files WHERE scanId=?", (scanid,))
        return cur.fetchall()
    except sqlite3.Error as e:
        print(e)