from datetime import datetime

from controllers.accounts import clean
from models.accounts import require, people
from models import bookings
from models.database import transaction

FARES = {"Standard": 18, "Comfort": 26, "XL": 36}
ACTIVE = ("Requested", "Accepted", "In progress")


# Function | Returns the current user, visible rides and any people the administrator can
# manage.
def dashboard(actor):
    with transaction() as db:
        user = require(db, actor)
        users = people(db) if user["role"] == "Admin" else []
        return user, bookings.visible(db, user), users


# Function | Checks the route, time, fare category and customer permission before creating a
# booking.
def book(actor, customer, pickup, destination, vehicle, when=""):
    pickup = clean(pickup, 150, "a pickup location")
    destination = clean(destination, 150, "a destination")
    if pickup.casefold() == destination.casefold():
        raise ValueError("Choose a different destination.")
    if vehicle not in FARES:
        raise ValueError("Choose a vehicle type.")
    pickup_time = datetime.now()
    if when.strip():
        try:
            pickup_time = datetime.strptime(when.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValueError("Enter a valid pickup time as YYYY-MM-DD HH:MM or leave it blank.")
        if pickup_time < datetime.now():
            raise ValueError("Choose a future time or leave it blank for now.")
    with transaction() as db:
        user = require(db, actor, "Customer", "Admin")
        if user["role"] == "Customer" and actor != customer:
            raise ValueError("Choose your own account.")
        require(db, customer, "Customer", lock=True)
        # MVC and CRUD Create. Pass the checked values and calculated fare to the model for
        # INSERT.
        return bookings.create(db, customer, pickup, destination, pickup_time, vehicle, FARES[vehicle])


# Function | Checks the user's role and current ride status before calling the appropriate
# model function.
def act(actor, booking_id, action):
    # Lock the driver and booking before checking the current state.
    # This prevents two drivers from accepting the same request.
    with transaction() as db:
        user = require(db, actor, lock=True)
        # CRUD Read. Check the latest saved status while holding a lock on this booking.
        ride = bookings.lock_booking(db, booking_id)
        if not ride:
            raise ValueError("Booking not found.")
        status = ride["status"]
        admin = user["role"] == "Admin"
        assigned = actor == ride["driver_id"]
        owner = actor == ride["customer_id"]
        if action in ("Accept", "Decline"):
            if (user["role"] != "Driver" or not user["available"] or
                    user["approval"] != "Approved" or user["vehicle_type"] != ride["vehicle_type"]
                    or status != "Requested" or bookings.declined(db, booking_id, actor)):
                raise ValueError("This request is unavailable. Refresh the list.")
            if action == "Decline":
                # CRUD Create. A decline adds a row to declined_requests for this driver only.
                bookings.decline(db, booking_id, actor)
                return
            if bookings.current_ride(db, actor):
                raise ValueError("Finish your current ride before accepting another.")
            car = user["vehicle"] + "  ·  " + user["plate"]
            bookings.assign(db, booking_id, actor, car)
        elif action == "Start" and assigned and status == "Accepted":
            bookings.start(db, booking_id)
        elif action == "Complete" and assigned and status == "In progress":
            bookings.complete(db, booking_id)
        elif action == "Cancel" and (admin or owner or assigned) and status in ("Requested", "Accepted"):
            # CRUD Update. Cancelling changes the status, so the customer can still see the
            # trip.
            bookings.cancel(db, booking_id)
        elif action in ("Mark paid", "Mark unpaid") and admin and status == "Completed":
            bookings.set_paid(db, booking_id, action == "Mark paid")
        else:
            raise ValueError("That action is unavailable. Refresh to see the latest ride status.")
