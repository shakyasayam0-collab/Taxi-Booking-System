import hashlib
import hmac
import secrets


# Function | Generates a salt for a new password or reuses the saved salt when checking a
# login.
def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000)
    return salt + ":" + digest.hex()


# Function | Hashes the entered password with the original salt and compares the two hashes.
def matches(password, stored):
    return hmac.compare_digest(hash_password(password, stored.split(":")[0]), stored)


# Function | CRUD READ | Join the user and optional driver record. A lock protects a pending
# change.
def profile(db, user_id, lock=False):
    sql = """SELECT u.id,role,name,email,phone,address,username,enabled,
             vehicle_type,vehicle,plate,licence,approval,review_note,location,available,
             (document IS NOT NULL) AS has_document
             FROM users u LEFT JOIN drivers d ON u.id=d.user_id WHERE u.id=%s"""
    return db.one(sql + (" FOR UPDATE" if lock else ""), user_id)


# Function | CRUD READ | Load the account, then reject disabled users and roles without
# permission.
def require(db, user_id, *roles, lock=False):
    user = profile(db, user_id, lock)
    if not user or not user["enabled"] or (roles and user["role"] not in roles):
        raise ValueError("This account cannot perform that action. Check your access or sign in again.")
    return user


# Function | CRUD READ | List customers and drivers for the administrator.
def people(db):
    return db.all("""SELECT u.id,name,username,email,phone,role,enabled,vehicle_type,
                     vehicle,plate,approval,location,available
                     FROM users u LEFT JOIN drivers d ON u.id=d.user_id
                     WHERE role <> 'Admin' ORDER BY name""")


# Function | CRUD CREATE | Insert login and contact details. Return the new user ID.
def add_user(db, role, details, username, password_hash):
    sql = """INSERT INTO users(role,name,email,phone,address,username,password_hash) VALUES
        (%s,%s,%s,%s,%s,%s,%s)"""
    return db.run(sql, role, *details, username, password_hash)


# Function | CRUD CREATE | Link vehicle and licence details to the new driver's user ID.
def add_driver(db, uid, car, document):
    sql = """INSERT INTO drivers(user_id,vehicle_type,vehicle,plate,licence,document) VALUES
        (%s,%s,%s,%s,%s,%s)"""
    return db.run(sql, uid, *car, document)


# Function | CRUD READ | Find an enabled account by role and username, email or phone.
def find_login(db, role, identity):
    sql = """SELECT id,password_hash FROM users WHERE role=%s AND enabled=1 AND (username=%s
        OR email=%s OR phone=%s)"""
    return db.one(sql, role, identity, identity, identity)


# Function | CRUD UPDATE | Replace the selected user's contact details.
def save_contact(db, uid, details):
    sql = """UPDATE users SET name=%s,email=%s,phone=%s,address=%s WHERE id=%s"""
    return db.run(sql, *details, uid)


# Function | CRUD READ | Fetch the saved password hash before authorizing a password change.
def password_for(db, uid):
    sql = """SELECT password_hash FROM users WHERE id=%s"""
    return db.one(sql, uid)


# Function | CRUD UPDATE | Store the new password hash for the selected account.
def save_password(db, uid, password_hash):
    sql = """UPDATE users SET password_hash=%s WHERE id=%s"""
    return db.run(sql, password_hash, uid)


# Function | CRUD READ | Check for an unfinished trip before changing account or vehicle
# details.
def open_booking(db, uid):
    sql = """SELECT id FROM bookings WHERE (customer_id=%s OR driver_id=%s) AND status IN
        ('Requested','Accepted','In progress') FOR UPDATE"""
    return db.one(sql, uid, uid)


# Function | CRUD READ | Lock the selected user row and check the role before changing access.
def lock_role(db, uid):
    sql = """SELECT role FROM users WHERE id=%s FOR UPDATE"""
    return db.one(sql, uid)


# Function | CRUD UPDATE | Stop offering new requests to this driver.
def go_offline(db, uid):
    sql = """UPDATE drivers SET available=0 WHERE user_id=%s"""
    return db.run(sql, uid)


# Function | CRUD UPDATE | Enable or disable login. The user row and booking history remain
# saved.
def set_enabled(db, uid, enabled):
    sql = """UPDATE users SET enabled=%s WHERE id=%s"""
    return db.run(sql, enabled, uid)


# Function | CRUD UPDATE | Save the driver's location and online status.
def set_availability(db, uid, location, online):
    sql = """UPDATE drivers SET location=%s,available=%s WHERE user_id=%s"""
    return db.run(sql, location, online, uid)


# Function | CRUD READ | Retrieve the uploaded image only when someone opens it.
def licence_image(db, uid):
    sql = """SELECT document FROM drivers WHERE user_id=%s"""
    return db.one(sql, uid)


# Function | CRUD UPDATE | Save vehicle changes, keep the previous image if needed and request
# a new review.
def save_vehicle(db, uid, car, document):
    sql = """UPDATE drivers SET vehicle_type=%s,vehicle=%s,plate=%s,licence=%s,
        document=COALESCE(%s,document),approval='Pending',available=0,review_note=''
        WHERE user_id=%s"""
    return db.run(sql, *car, document, uid)


# Function | CRUD UPDATE | Save the administrator's decision and feedback. The driver starts
# offline.
def save_review(db, uid, status, note):
    sql = """UPDATE drivers SET approval=%s,review_note=%s,available=0 WHERE user_id=%s"""
    return db.run(sql, status, note, uid)
