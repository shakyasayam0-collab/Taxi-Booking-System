import csv
from tkinter import messagebox
from controllers import rides
from views.ui import *
from views.dashboard import badge, chart, money, ride_list, stats


# Function | Builds the ride form and displays the price for the chosen vehicle type.
def booking(app, parent):
    left, right = columns(parent, (3, 2))
    f = panel(left, "Plan your ride")
    if app.role == "Admin":
        customers = {f'{p["name"]} (@{p["username"]})':p["id"] for p in app.people
                     if p["role"] == "Customer" and p["enabled"]}
        if not customers:
            line(f, "An active customer account is required.")
            return
        customer = field(f, "Passenger", choices=list(customers))
    pickup = field(f, "Pickup location")
    destination = field(f, "Drop-off location")
    vehicle = field(f, "Vehicle type", choices=list(rides.FARES))
    when = field(f, "Pickup time (optional)")
    line(f, "Leave blank for now, or use YYYY-MM-DD HH:MM in local time.", 9, MUTED, 8, wraplength=360)
    quote = line(f, "", 16, bold=True, gap=8)
    # Callback | Reads the selected vehicle with get() and changes the fare label with
    # config().
    def update(event=None):
        quote.config(text="Total fare    "+money(rides.FARES[vehicle.get()]))
    # Event binding. Pass the update function itself so Tkinter can call it when the selection
    # changes.
    vehicle.bind("<<ComboboxSelected>>", update)
    update()
    # Callback | Reads the form, calls rides.book() and opens the new booking using its
    # returned ID.
    def submit():
        uid = customers[customer.get()] if app.role == "Admin" else app.uid
        # MVC. This view calls a controller function. The controller asks the model to insert
        # the booking.
        number = rides.book(app.uid, uid, pickup.get(), destination.get(), vehicle.get(), when.get())
        # OOP method call. Ask the existing QuickRide object to display the saved booking.
        app.show("Ride details", number)
    button(f, "Confirm booking    →", submit).pack(fill="x", pady=8)
    info = panel(right, "Ride options")
    for name, price in rides.FARES.items():
        line(info, name+"     "+money(price), 12, bold=True, gap=6)
    line(info, "These are fixed demo fares in US dollars. A driver with the selected vehicle type can accept your request. The demo driver uses Standard.", 10, MUTED, gap=10, wraplength=240)


# Function | Displays the appropriate requests, trips or payment records for this page.
def listing(app, parent):
    page = app.page
    rows = app.rides
    if page == "Available Requests":
        rows = [r for r in rows if r["status"] == "Requested"]
        line(parent, "Go online in Availability to see matching requests. Declined requests stay hidden for you.", 10, MUTED, gap=(0, 12))
    elif page in ("My Bookings", "My Rides"):
        rows = [r for r in rows if r["status"] in rides.ACTIVE and
                (app.role != "Driver" or r["driver_id"] == app.uid)]
    elif page == "Ride History":
        rows = [r for r in rows if r["driver_id"] == app.uid and r["status"] not in rides.ACTIVE]
    elif page == "Payments":
        rows = [r for r in rows if r["status"] == "Completed"]
        stats(parent, [("Collected", money(sum(r["fare"] for r in rows if r["paid"]))),
                      ("Outstanding", money(sum(r["fare"] for r in rows if not r["paid"])))])
    f = panel(parent)
    a, b = columns(f, (3, 1))
    search = field(a, "Find by ID, route or name")
    choices = ["All", "Paid", "Unpaid"] if page == "Payments" else ["All", *rides.ACTIVE, "Completed", "Cancelled"]
    state = field(b, "Filter", choices=choices)
    results = row(f, pady=(15, 0))
    # Callback | Filters the already loaded rides by text and status without changing MySQL.
    def refresh(event=None):
        clear(results)
        matches = []
        for r in rows:
            text = f'QR-{r["id"]:04} {r["pickup"]} {r["destination"]} {r["customer"]} {r["driver"] or ""}'
            status = ("Paid" if r["paid"] else "Unpaid") if page == "Payments" else r["status"]
            if search.get().casefold() in text.casefold() and state.get() in ("All", status):
                matches.append(r)
        ride_list(app, results, matches)
    search.bind("<KeyRelease>", refresh)
    state.bind("<<ComboboxSelected>>", refresh)
    refresh()


# Function | Shows one visible booking and the actions available at its current stage.
def detail(app, parent):
    r = next((r for r in app.rides if r["id"] == app.target), None)
    if not r:
        line(parent, "This ride is no longer available. Refresh the request list.")
        return
    f = panel(parent, f'Booking QR-{r["id"]:04}')
    badge(f, r["status"]).pack(anchor="w")
    a, b = columns(f)
    items = [(a, "Pickup", r["pickup"]), (a, "Destination", r["destination"]),
             (a, "Pickup time", r["pickup_time"].strftime("%d %b %Y, %H:%M")),
             (a, "Vehicle", r["vehicle_type"]+"   "+(r["car_details"] or "")),
             (b, "Passenger", r["customer"]), (b, "Driver", r["driver"] or "Unassigned"),
             (b, "Fare", money(r["fare"]))]
    if r["status"] in ("Accepted", "In progress"):
        items.extend([(b, "Driver phone", r["driver_phone"]), (b, "Passenger phone", r["customer_phone"]),
                      (b, "Driver’s last entered location", r["location"] or "Unknown")])
    if r["status"] == "Completed":
        items.append((b, "Payment record", "Paid" if r["paid"] else "Unpaid"))
    for col, title, value in items:
        line(col, title, 9, MUTED, gap=(13, 1))
        line(col, value, 12, bold=True, wraplength=300)
    options = []
    if app.role == "Driver":
        options = {"Requested":["Accept", "Decline"], "Accepted":["Start", "Cancel"],
                   "In progress":["Complete"]}.get(r["status"], [])
    elif r["status"] in ("Requested", "Accepted"):
        options = ["Cancel"]
    elif app.role == "Admin" and r["status"] == "Completed":
        options = ["Mark unpaid" if r["paid"] else "Mark paid"]
    # Callback | Confirms sensitive actions and passes the selected action to rides.act().
    def perform(name):
        if name in ("Cancel", "Decline", "Complete", "Mark paid", "Mark unpaid"):
            if not messagebox.askyesno("Confirm", name+" for this booking?"):
                return
        rides.act(app.uid, r["id"], name)
        if name == "Decline":
            app.show("Available Requests")
        else:
            app.show("Ride details", r["id"])
    bar = row(f, pady=(22, 0))
    for name in options:
        action(bar, name, lambda n=name:perform(n), "red" if name in ("Cancel", "Decline") else "gold")
    action(bar, "Dashboard", lambda:app.show("Dashboard"), "soft")


# Function | Displays totals and a chart using the administrator's booking records.
def reports(app, parent):
    done = [r for r in app.rides if r["status"] == "Completed"]
    stats(parent, [("Completed", len(done)), ("Cancelled", sum(r["status"] == "Cancelled" for r in app.rides)),
                  ("Completed fares", money(sum(r["fare"] for r in done))),
                  ("Collected", money(sum(r["fare"] for r in done if r["paid"])))])
    chart(panel(parent, "Last seven days"), app.rides)
    # Callback | Writes the selected report columns to a CSV file on the computer.
    def export():
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="QuickRide_bookings.csv",
                                           filetypes=[("CSV", "*.csv")])
        if not path:
            return
        keys = ["id", "customer", "driver", "pickup", "destination", "pickup_time", "vehicle_type",
                "status", "fare", "paid", "finished_at"]
        with open(path, "w", newline="", encoding="utf-8-sig") as out:
            writer = csv.writer(out)
            writer.writerow(keys)
            for r in app.rides:
                data = []
                for key in keys:
                    value = r[key]
                    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                        value = "'"+value
                    data.append(value)
                writer.writerow(data)
        messagebox.showinfo("Reports", "Booking report saved.")
    button(parent, "Export all bookings to CSV", export).pack(anchor="w")
