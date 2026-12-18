import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path
import mysql.connector

from controllers import accounts as users, rides
from models import database

PASSWORD = "Ride1234!"
ROOT = Path(__file__).resolve().parents[1]


# Function | Loads the project schema into the temporary test database.
def apply_schema(connection, name):
    sql = (ROOT/"schema.sql").read_text(encoding="utf8")
    sql = "\n".join(s for s in sql.splitlines() if not s.startswith("--"))
    sql = sql.replace("DATABASE IF NOT EXISTS quickride", "DATABASE IF NOT EXISTS "+name)
    sql = sql.replace("USE quickride", "USE "+name)
    with connection.cursor() as cursor:
        for statement in sql.split(";"):
            if statement.strip():
                cursor.execute(statement)


# Class | OOP inheritance. This subclass uses the test runner and assertions from
# unittest.TestCase.
class TestQuickRide(unittest.TestCase):
    # Class method | Runs once for this test class. cls refers to the class shared by all
    # these tests.
    @classmethod
    def setUpClass(cls):
        options = database.settings()
        options.pop("database")
        cls.server = mysql.connector.connect(**options)
        cls.addClassCleanup(cls.server.close)
        name = "quickride_test_"+secrets.token_hex(8)
        with cls.server.cursor() as cursor:
            cursor.execute("CREATE DATABASE "+name+" CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cls.addClassCleanup(cls.drop_test_database, name)
        apply_schema(cls.server, name)
        apply_schema(cls.server, name)
        # Redirect model connections to the temporary database for the duration of the tests.
        change = patch.object(database, "settings", return_value=dict(options, database=name))
        change.start()
        cls.addClassCleanup(change.stop)
        cls.c = users.login("Customer", "customer", PASSWORD)
        cls.d = users.login("Driver", "driver@quickride.com", PASSWORD)
        cls.a = users.login("Admin", "1 (202) 555-0103", PASSWORD)

    # Class method | Removes the temporary database after testing. DROP DATABASE removes the
    # whole schema.
    @classmethod
    def drop_test_database(cls, name):
        with cls.server.cursor() as cursor:
            cursor.execute("DROP DATABASE "+name)

    # Instance method | Overrides the test runner's setup hook. It resets sample data before
    # each test.
    def setUp(self):
        with database.transaction() as db:
            # CRUD Delete. These DELETE statements remove rows only in the temporary test
            # database. Remove dependent rows first.
            db.run("DELETE FROM declined_requests")
            db.run("DELETE FROM bookings")
            db.run("DELETE FROM drivers WHERE user_id<>%s", self.d)
            db.run("DELETE FROM users WHERE id NOT IN (%s,%s,%s)", self.c, self.d, self.a)
            db.run("UPDATE users SET enabled=1")
            db.run("UPDATE drivers SET available=1")

    # Instance method | Creates a sample booking for tests that need a pending trip.
    def request(self):
        return rides.book(self.c, self.c, "Station", "City Hall", "Standard")

    # Instance method | Registers a sample account using the same controller as the
    # registration screen.
    def signup(self, role="Driver", name="Test User"):
        data = dict(name=name, email="new@example.com", phone="1234567890", address="City",
                    username="newuser", password=PASSWORD, confirm=PASSWORD, vehicle_type="Standard",
                    vehicle="Demo car", plate="TEST 8", licence="FAKE 9", document=b"sample")
        return users.register(role, data)

    # Instance method | Creates and approves a second online driver for matching tests.
    def second_driver(self):
        uid = self.signup()
        users.review(self.a, uid, True)
        users.availability(uid, "Park", True)
        return uid

    # Instance method | Checks the demo accounts and verifies that restricted operations are
    # blocked.
    def test_seed_and_access(self):
        self.assertEqual(len(users.directory(self.a)), 2)
        self.assertRaises(ValueError, users.login, "Driver", "customer", PASSWORD)
        self.assertRaises(ValueError, users.login, "Admin", "admin", "wrong")
        self.assertRaises(ValueError, users.directory, self.c)
        self.assertRaises(ValueError, users.details, self.d, self.c)
        self.assertRaises(ValueError, users.review, self.c, self.d, True)

    # Instance method | Checks the booking lifecycle, including invalid actions and payment
    # updates.
    def test_full_trip(self):
        rid = self.request()
        self.assertEqual(rides.dashboard(self.d)[1][0]["id"], rid)
        self.assertRaises(ValueError, rides.act, self.c, rid, "Accept")
        rides.act(self.d, rid, "Accept")
        self.assertRaises(ValueError, rides.act, self.d, rid, "Complete")
        other = self.request()
        self.assertRaises(ValueError, rides.act, self.d, other, "Accept")
        rides.act(self.d, rid, "Start")
        self.assertRaises(ValueError, rides.act, self.d, other, "Accept")
        self.assertRaises(ValueError, rides.act, self.c, rid, "Cancel")
        rides.act(self.d, rid, "Complete")
        self.assertRaises(ValueError, rides.act, self.d, rid, "Mark paid")
        rides.act(self.a, rid, "Mark paid")
        trip = next(r for r in rides.dashboard(self.c)[1] if r["id"] == rid)
        self.assertEqual((trip["status"], trip["paid"], trip["fare"]), ("Completed", 1, 18))
        rides.act(self.a, rid, "Mark unpaid")
        rides.act(self.c, other, "Cancel")

    # Instance method | Checks both registration roles reject a name containing a digit.
    def test_reject_numbers_in_full_name(self):
        for role in ("Customer", "Driver"):
            with self.assertRaisesRegex(ValueError, "letters and spaces"):
                self.signup(role, "Sam1")

    # Instance method | Checks document decisions, account access and password reset.
    def test_registration_review_and_disable(self):
        uid = self.signup()
        self.assertRaises(ValueError, users.availability, uid, "Park", True)
        self.assertEqual(users.document(self.a, uid), b"sample")
        users.review(self.a, uid, False, "Replace image")
        users.submit_vehicle(uid, uid, dict(vehicle_type="XL", vehicle="Van", plate="XL1", licence="NEW"))
        users.review(self.a, uid, True)
        users.availability(uid, "Park", True)
        self.request()
        self.assertFalse(rides.dashboard(uid)[1])
        users.toggle_account(self.a, uid, False)
        self.assertRaises(ValueError, users.login, "Driver", "newuser", PASSWORD)
        self.assertRaises(ValueError, rides.dashboard, uid)
        users.toggle_account(self.a, uid, True)
        users.change_password(self.a, uid, PASSWORD, "Another123", "Another123")
        self.assertEqual(users.login("Driver", "newuser", "Another123"), uid)

    # Instance method | Checks that another driver can accept a declined ride and the admin
    # can cancel it.
    def test_decline_and_cancel(self):
        second = self.second_driver()
        rid = rides.book(self.a, self.c, "Station", "Park", "Standard", "2099-07-08 15:00")
        rides.act(self.d, rid, "Decline")
        self.assertFalse(rides.dashboard(self.d)[1])
        rides.act(second, rid, "Accept")
        self.assertRaises(ValueError, users.toggle_account, self.a, second, False)
        rides.act(self.a, rid, "Cancel")
        self.assertEqual(rides.dashboard(self.c)[1][0]["status"], "Cancelled")

    # Instance method | Runs two acceptance attempts and checks that exactly one succeeds.
    def test_two_drivers_compete(self):
        second = self.second_driver()
        rid = self.request()
        # Nested function | Returns whether this particular driver successfully claimed the
        # booking.
        def attempt(uid):
            try:
                rides.act(uid, rid, "Accept")
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, [self.d, second])), 1)

    # Instance method | Checks invalid booking input, offline drivers and access to another
    # user's ride.
    def test_validation_and_customer_privacy(self):
        other = self.signup("Customer")
        rid = self.request()
        self.assertFalse(rides.dashboard(other)[1])
        self.assertRaises(ValueError, rides.act, other, rid, "Cancel")
        self.assertRaises(ValueError, rides.book, self.c, other, "A", "B", "Standard")
        self.assertRaises(ValueError, rides.book, self.c, self.c, "A", " a ", "Standard")
        self.assertRaises(ValueError, rides.book, self.c, self.c, "A", "B", "XL", "2000-01-01 12:00")
        users.availability(self.d, "", False)
        self.assertRaises(ValueError, rides.act, self.d, rid, "Accept")
        self.assertRaises(ValueError, users.toggle_account, self.a, self.c, False)
