# Shared SELECT query used by visible() for every account role. The joins provide the
# passenger/driver names, contact numbers and driver's latest location required by the views.
SELECT_RIDES = """
    SELECT b.id, b.customer_id, b.driver_id, b.pickup, b.destination, b.pickup_time,
           b.vehicle_type, b.fare, b.status, b.car_details, b.finished_at, b.paid,
           c.name AS customer, d.name AS driver, d.phone AS driver_phone,
           c.phone AS customer_phone, dr.location AS location
    FROM bookings b
    JOIN users c ON c.id = b.customer_id
    LEFT JOIN users d ON d.id = b.driver_id
    LEFT JOIN drivers dr ON dr.user_id = b.driver_id
"""


# Function | CRUD READ | Filter bookings by role. A driver sees assigned rides and eligible
# open requests.
def visible(db, user):
    uid = user["id"]
    if user["role"] == "Admin":
        return db.all(SELECT_RIDES + " ORDER BY b.id DESC")
    if user["role"] == "Customer":
        return db.all(SELECT_RIDES + " WHERE customer_id=%s ORDER BY b.id DESC", uid)
    online = user["available"] and user["approval"] == "Approved"
    return db.all(SELECT_RIDES + """
        WHERE b.driver_id=%s OR
        (%s AND b.status='Requested' AND b.vehicle_type=%s AND NOT EXISTS
          (SELECT 1 FROM declined_requests r WHERE r.booking_id=b.id AND r.driver_id=%s))
        ORDER BY b.pickup_time DESC,b.id DESC""", uid, online, user["vehicle_type"], uid)


# Function | CRUD CREATE | Insert a booking and return its ID. MySQL sets the initial status
# to Requested.
def create(db, customer, pickup, destination, pickup_time, vehicle, fare):
    sql = """INSERT INTO bookings
        (customer_id, pickup, destination, pickup_time, vehicle_type, fare)
        VALUES (%s, %s, %s, %s, %s, %s)"""
    return db.run(sql, customer, pickup, destination, pickup_time, vehicle, fare)


# Function | CRUD READ | SELECT FOR UPDATE locks this booking until the transaction finishes.
def lock_booking(db, booking_id):
    sql = """SELECT * FROM bookings WHERE id=%s FOR UPDATE"""
    return db.one(sql, booking_id)


# Function | CRUD READ | Check whether this driver already declined this particular request.
def declined(db, booking_id, driver):
    sql = """SELECT 1 FROM declined_requests WHERE booking_id=%s AND driver_id=%s"""
    return db.one(sql, booking_id, driver)


# Function | CRUD CREATE | Insert a driver and booking pair. Other drivers can still see the
# request.
def decline(db, booking_id, driver):
    sql = """INSERT INTO declined_requests VALUES (%s,%s)"""
    return db.run(sql, booking_id, driver)


# Function | CRUD READ | Look for an accepted or ongoing ride before assigning another one.
def current_ride(db, driver):
    sql = """SELECT id FROM bookings WHERE driver_id=%s
             AND status IN ('Accepted', 'In progress') FOR UPDATE"""
    return db.one(sql, driver)


# Function | CRUD UPDATE | Save the driver and car details and mark the booking Accepted.
def assign(db, booking_id, driver, car):
    sql = """UPDATE bookings SET driver_id=%s,car_details=%s,status='Accepted' WHERE id=%s"""
    return db.run(sql, driver, car, booking_id)


# Function | CRUD UPDATE | Change the booking status to In progress.
def start(db, booking_id):
    sql = """UPDATE bookings SET status='In progress' WHERE id=%s"""
    return db.run(sql, booking_id)


# Function | CRUD UPDATE | Mark the ride Completed and save the finish time.
def complete(db, booking_id):
    sql = """UPDATE bookings SET status='Completed',finished_at=NOW() WHERE id=%s"""
    return db.run(sql, booking_id)


# Function | CRUD UPDATE | Keep the booking for history and change its status to Cancelled.
def cancel(db, booking_id):
    sql = """UPDATE bookings SET status='Cancelled',finished_at=NOW() WHERE id=%s"""
    return db.run(sql, booking_id)


# Function | CRUD UPDATE | Record whether payment was received. This does not process a
# payment.
def set_paid(db, booking_id, paid):
    sql = """UPDATE bookings SET paid=%s WHERE id=%s"""
    return db.run(sql, paid, booking_id)
