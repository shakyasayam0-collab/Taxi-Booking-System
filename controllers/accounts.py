import re
import unicodedata

from models import accounts
from models.database import transaction
from models.accounts import hash_password, matches, require, people, profile


# Function | Removes extra spaces and checks that a required text field fits its database
# column.
def clean(value, limit, label):
    value = " ".join(value.split())
    if not value or len(value) > limit:
        raise ValueError(f"Enter {label} (up to {limit} characters).")
    return value


# Function | Removes common formatting and checks that the remaining characters are digits.
def phone_number(value):
    number = re.sub(r"[ ()+.-]", "", value)
    if not re.fullmatch(r"[0-9]{7,15}", number):
        raise ValueError("Enter a phone number with 7 to 15 digits.")
    return number


# Function | Checks each character while the user types or pastes a name.
def name_characters(text):
    # Some letters use separate vowel signs or accents, including Nepali names.
    for i, char in enumerate(text):
        if char.isalpha() or char == " ":
            continue
        if i > 0 and text[i-1] != " " and unicodedata.category(char) in ("Mn", "Mc"):
            continue
        return False
    return True


# Function | Checks the name again before saving, even if the form validation was bypassed.
def full_name(text):
    if not text.strip() or not name_characters(text):
        raise ValueError("Enter a full name using only letters and spaces.")
    return clean(text, 80, "a full name")


# Function | Validates the name, email, phone and address shared by registration and profile
# editing.
def contact(data):
    name = full_name(data["name"])
    email = clean(data["email"], 120, "an email address").lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Check the email address.")
    return (name, email, phone_number(data["phone"]),
            clean(data["address"], 180, "an address"))


# Function | Checks length and confirmation before asking the model to hash the password.
def password_value(password, confirm):
    if len(password.strip()) < 8 or len(password) > 128:
        raise ValueError("Use a password with 8 to 128 characters.")
    if password != confirm:
        raise ValueError("The passwords do not match.")
    return hash_password(password)


# Function | Checks vehicle type, model, plate and licence, then returns the values in
# database order.
def vehicle_fields(data):
    if data["vehicle_type"] not in ("Standard", "Comfort", "XL"):
        raise ValueError("Choose a vehicle type.")
    return (data["vehicle_type"], clean(data["vehicle"], 80, "the vehicle model"),
            clean(data["plate"], 24, "the plate").upper(),
            clean(data["licence"], 48, "the licence number").upper())


# Function | Validates the form and calls the model to create the user and any required driver
# record.
def register(role, data):
    if role not in ("Customer", "Driver"):
        raise ValueError("Choose Customer or Driver.")
    username = data["username"].strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_.-]{2,39}", username):
        raise ValueError("Start the username with a letter. Use 3–40 letters, digits, dots, dashes or underscores.")
    details = contact(data)
    password = password_value(data["password"], data["confirm"])
    if role == "Driver":
        car = vehicle_fields(data)
        if not data.get("document"):
            raise ValueError("Attach a sample licence image for review.")
    with transaction() as db:
        # CRUD Create. The model inserts the user and returns the new ID.
        uid = accounts.add_user(db, role, details, username, password)
        if role == "Driver":
            accounts.add_driver(db, uid, car, data["document"])
    return uid


# Function | Finds the account, checks its password and returns the user ID for the session.
def login(role, identity, password):
    identity = identity.strip()
    if re.fullmatch(r"[0-9+ ().-]+", identity):
        identity = phone_number(identity)
    with transaction() as db:
        # CRUD Read. The model retrieves the account for the password check.
        user = accounts.find_login(db, role, identity)
        if not user or not matches(password, user["password_hash"]):
            raise ValueError("Check the role, login and password, or ask the admin if your account is active.")
        return user["id"]


# Function | Lets users view themselves and lets administrators inspect another account.
def details(actor, target=None):
    with transaction() as db:
        me = require(db, actor)
        if target is None or target == actor:
            return me
        if me["role"] != "Admin":
            raise ValueError("Admin access required.")
        return profile(db, target)


# Function | Checks administrator access before returning the customer and driver list.
def directory(actor):
    with transaction() as db:
        require(db, actor, "Admin")
        return people(db)


# Function | Checks permission and validates the new contact details before saving.
def update_contact(actor, target, data):
    with transaction() as db:
        me = require(db, actor, lock=True)
        if actor != target and me["role"] != "Admin":
            raise ValueError("Admin access required.")
        accounts.save_contact(db, target, contact(data))


# Function | Verifies the acting user's password before changing their own or resetting
# another account.
def change_password(actor, target, current, password, confirm):
    with transaction() as db:
        me = require(db, actor, lock=True)
        if actor != target and me["role"] != "Admin":
            raise ValueError("Admin access required.")
        stored = accounts.password_for(db, actor)
        if not matches(current, stored["password_hash"]):
            raise ValueError("Your current password is incorrect.")
        accounts.save_password(db, target, password_value(password, confirm))


# Function | Stops an account or vehicle change if the person still has an open booking.
def check_idle(db, uid):
    if accounts.open_booking(db, uid):
        raise ValueError("Finish or cancel open bookings first.")


# Function | Checks the role and open rides before enabling or disabling access.
def toggle_account(actor, target, enabled):
    with transaction() as db:
        require(db, actor, "Admin")
        user = accounts.lock_role(db, target)
        if not user or user["role"] == "Admin":
            raise ValueError("Select a customer or driver.")
        if not enabled:
            check_idle(db, target)
            accounts.go_offline(db, target)
        # CRUD Update. Disabling login preserves the account and its history.
        accounts.set_enabled(db, target, enabled)


# Function | Allows only approved drivers with a location to go online.
def availability(actor, location, online):
    with transaction() as db:
        driver = require(db, actor, "Driver", lock=True)
        if online and driver["approval"] != "Approved":
            raise ValueError("Wait for admin approval before going online.")
        location = clean(location, 120, "your location") if online else location.strip()[:120]
        accounts.set_availability(db, actor, location, online)


# Function | Checks access before asking the model for the uploaded licence image.
def document(actor, target):
    details(actor, target)
    with transaction() as db:
        return accounts.licence_image(db, target)["document"]


# Function | Validates a vehicle change and sends the driver back for approval.
def submit_vehicle(actor, target, data):
    with transaction() as db:
        if actor != target:
            require(db, actor, "Admin")
        driver = require(db, target, "Driver", lock=True)
        check_idle(db, target)
        if not driver["has_document"] and not data.get("document"):
            raise ValueError("Attach a sample licence image before submitting.")
        accounts.save_vehicle(db, target, vehicle_fields(data), data.get("document"))


# Function | Checks administrator access and the driver's documents before saving the
# decision.
def review(actor, target, approve, note=""):
    with transaction() as db:
        require(db, actor, "Admin")
        driver = require(db, target, "Driver", lock=True)
        check_idle(db, target)
        if approve and not driver["has_document"]:
            raise ValueError("Ask the driver to submit a sample licence first.")
        if not approve:
            note = clean(note, 200, "a reason for rejection")
        accounts.save_review(db, target, "Approved" if approve else "Rejected", note)
