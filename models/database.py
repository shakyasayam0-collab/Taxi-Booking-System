from configparser import ConfigParser
from contextlib import contextmanager
from pathlib import Path

import mysql.connector

CONFIG = Path(__file__).resolve().parents[1] / "database.ini"


# Function | Reads database.ini and returns the connection options as a dictionary.
def settings():
    config = ConfigParser(interpolation=None)
    config.read(CONFIG, encoding="utf-8-sig")
    if "mysql" not in config:
        raise ValueError("Check the [mysql] section of database.ini.")
    options = dict(config["mysql"])
    options["port"] = int(options["port"])
    return options


# Class | OOP class. Encapsulates a MySQL cursor and the methods that use it.
class Queries:
    # Instance method | Stores the cursor on this object so its other methods can use
    # self.cursor.
    def __init__(self, cursor):
        self.cursor = cursor

    # Instance method | Executes a parameterized SQL statement. *values collects the values
    # supplied by the caller.
    def run(self, sql, *values):
        # Library method. MySQL Connector binds values to the SQL placeholders.
        self.cursor.execute(sql, values)
        # After an INSERT, this can give the generated ID. A SELECT reads its rows separately.
        return self.cursor.lastrowid

    # Instance method | Runs a query and returns every matching row as a list of dictionaries.
    def all(self, sql, *values):
        self.run(sql, *values)
        return self.cursor.fetchall()

    # Instance method | Reuses self.all() and returns the first row, or None if nothing
    # matched.
    def one(self, sql, *values):
        rows = self.all(sql, *values)
        return rows[0] if rows else None


# Function | The decorator lets callers use with transaction() as db to group related database
# changes.
@contextmanager
def transaction():
    connection = mysql.connector.connect(**settings(), connection_timeout=5)
    try:
        with connection.cursor(dictionary=True, buffered=True) as cursor:
            # OOP object creation. The caller receives this Queries instance as db.
            yield Queries(cursor)
        # Save the whole transaction when every step succeeds.
        connection.commit()
    except Exception:
        # Undo uncommitted changes if a step fails. For example, a failed driver insert also
        # undoes the user insert.
        connection.rollback()
        raise
    finally:
        # finally runs on success and failure, so the connection is always released.
        connection.close()
