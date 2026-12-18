from datetime import datetime, date, timedelta
from views.ui import *
from controllers.rides import ACTIVE
from controllers import accounts, rides
from tkinter import messagebox


# Function | Formats a number as a dollar amount with two decimal places.
def money(value):
    return f"${value:,.2f}"


# Function | Builds a colored label for a booking or approval status.
def badge(parent, status):
    bg, fg = {"Completed":("#DCF5EF", GREEN), "Approved":("#DCF5EF", GREEN),
              "Cancelled":("#FCEAED", RED), "Rejected":("#FCEAED", RED),
              "Requested":("#FFF3D5", "#855100"), "Pending":("#FFF3D5", "#855100")}.get(status, (BLUE, NAVY))
    w = label(parent, status, 9, fg, True)
    w.config(bg=bg, padx=8, pady=4)
    return w


# Function | Shows the supplied totals in equal-width cards.
def stats(parent, items):
    boxes = columns(parent, [1] * len(items))
    for col, (title, value) in zip(boxes, items):
        f = panel(col, pad=12)
        line(f, title, 10, MUTED)
        line(f, str(value), 15, bold=True, gap=(5, 0))


# Function | Groups finished rides by day and displays seven days of earnings or ride counts.
def chart(parent, rides, earnings=False):
    days = [date.today()-timedelta(days=i) for i in reversed(range(7))]
    totals = []
    for day in days:
        finished = [r for r in rides if r["finished_at"] and r["finished_at"].date() == day]
        done = [r for r in finished if r["status"] == "Completed"]
        totals.append([sum(float(r["fare"]) for r in done)] if earnings else
                      [len(done), sum(r["status"] == "Cancelled" for r in finished)])
    if earnings:
        line(parent, money(sum(x[0] for x in totals)), 18, bold=True)
        line(parent, "Completed fares over the last 7 days", 9, MUTED)
    else:
        key = row(parent)
        label(key, "■  Completed     ", 9, NAVY).pack(side="left")
        label(key, "■  Cancelled", 9, "#A76500").pack(side="left")
    canvas = tk.Canvas(parent, height=152, highlightthickness=0, bg=WHITE)
    canvas.pack(fill="x")
    # Callback | Redraws the bars when the chart width changes.
    def draw(event):
        canvas.delete("all")
        width = event.width/7
        peak = max(1, max(max(v) for v in totals))
        canvas.create_line(0, 120, event.width, 120, fill=LINE)
        for i, counts in enumerate(totals):
            x = (i+.5)*width
            canvas.create_text(x, 138, text=days[i].strftime("%a"), fill=MUTED, font=(FONT, 9))
            for j, n in enumerate(counts):
                cx = x if earnings else x+(j-.5)*width*.34
                y = 120-95*n/peak
                color = GOLD if earnings or j else NAVY
                if n:
                    canvas.create_rectangle(cx-width*.12, y, cx+width*.12, 120, fill=color, outline="")
                    canvas.create_text(cx, y-10, text=f"{n:g}", fill=INK, font=(FONT, 9))
    canvas.bind("<Configure>", draw)


# Function | Displays each ride and connects its buttons to the correct booking ID.
def ride_list(app, parent, rows):
    if not rows:
        line(parent, "No rides to show yet.", 10, MUTED, gap=10)
    for r in rows:
        box(parent, LINE, height=1).pack(fill="x", pady=(8, 6))
        top = row(parent)
        action(top, "Open", lambda i=r["id"]:app.show("Ride details", i), "soft", "right")
        badge(top, r["status"]).pack(side="right", padx=8)
        label(top, f'QR-{r["id"]:04}   ·   {r["pickup_time"]:%b %d, %H:%M}', 9, MUTED).pack(side="left")
        line(parent, r["pickup"]+"   →   "+r["destination"], 11, bold=True, wraplength=460)
        person = r["customer"]
        if app.role == "Customer":
            person = r["driver"] or ("Unassigned" if r["status"] == "Cancelled" else "Awaiting driver")
        line(parent, f'{person}    ·    {r["vehicle_type"]}    ·    {money(r["fare"])}', 9, MUTED)
        if r["status"] == "Completed":
            line(parent, "Paid" if r["paid"] else "Unpaid", 9, GREEN if r["paid"] else MUTED)
        if app.role == "Driver" and r["status"] == "Requested":
            buttons = row(parent, pady=(8, 0))
            action(buttons, "Accept request", lambda i=r["id"]:respond(app, i, "Accept"), side="right")
            action(buttons, "Decline", lambda i=r["id"]:respond(app, i, "Decline"), "soft", "right")


# Function | Sends a driver's decision to the controller and refreshes the screen.
def respond(app, number, decision):
    if decision == "Decline" and not messagebox.askyesno("Decline request", "Hide this request from your list?"):
        return
    rides.act(app.uid, number, decision)
    if decision == "Accept":
        app.show("Ride details", number)
    else:
        app.refresh()


# Function | Adds a section title and a button that opens the full list.
def heading(app, parent, title, page):
    f = row(parent, pady=(0, 6))
    action(f, "View all   ›", lambda:app.show(page), "link", "right")
    label(f, title, 12, bold=True).pack(side="left")


# Function | Displays booking totals, recent trips and the current ride for the passenger.
def customer(app, parent, greeting):
    hero = box(parent, NAVY)
    hero.pack(fill="x", pady=(0, 16))
    tk.Label(hero, image=app.banner, bd=0, bg=NAVY).pack(side="right")
    f = box(hero, padx=23, pady=15)
    f.pack(side="left", fill="both", expand=True)
    line(f, greeting, 10, "#D7E6F4")
    line(f, "Where would you like to go today?", 17, WHITE, True, 5, wraplength=490)
    line(f, "Book a comfortable ride in just a few clicks.", 10, "#D7E6F4")
    button(f, "Book a taxi    →", lambda:app.show("Book a Taxi")).pack(anchor="w", pady=(12, 0))
    active = [r for r in app.rides if r["status"] in ACTIVE]
    done = [r for r in app.rides if r["status"] == "Completed"]
    stats(parent, [("Total bookings", len(app.rides)), ("Active bookings", len(active)),
                  ("Completed rides", len(done)), ("Total paid", money(sum(r["fare"] for r in done if r["paid"])))])
    left, right = columns(parent, (2, 1))
    f = panel(left)
    heading(app, f, "Recent bookings", "Booking History")
    ride_list(app, f, app.rides[:4])
    f = panel(right, "Active ride")
    if not active:
        line(f, "Your next ride will appear here.", 10, MUTED, wraplength=210)
        return
    r = max(active, key=lambda x: ACTIVE.index(x["status"]))
    badge(f, r["status"]).pack(anchor="w")
    for title, key in [("PICKUP", "pickup"), ("DESTINATION", "destination"), ("DRIVER", "driver")]:
        line(f, title, 8, MUTED, True, (15, 1))
        line(f, r[key] or "Awaiting acceptance", 11, bold=True, wraplength=210)
    button(f, "View ride details", lambda:app.show("Ride details", r["id"]), "navy").pack(fill="x", pady=(16, 0))


# Function | Displays available requests, assigned trips and earnings.
def driver(app, parent, greeting):
    me = app.user
    top = row(parent)
    # Callback | Switches availability or opens the form if more information is needed.
    def toggle():
        if not me["location"] or me["approval"] != "Approved":
            app.show("Availability")
            return
        accounts.availability(app.uid, me["location"], not me["available"])
        app.refresh()
    action(top, "Go offline" if me["available"] else "Go online", toggle, "soft", "right")
    label(top, greeting, 18, bold=True).pack(side="left")
    status = "Online  ·  "+me["location"] if me["available"] else "Offline"
    if me["approval"] != "Approved":
        status = "Document review: "+me["approval"]+". Check My Profile for details."
    line(parent, status, 10, GREEN if me["available"] else MUTED, gap=(0, 16))
    requests = [r for r in app.rides if r["status"] == "Requested"]
    mine = [r for r in app.rides if r["driver_id"] == app.uid]
    done = [r for r in mine if r["status"] == "Completed"]
    stats(parent, [("Total rides", len(mine)), ("Completed rides", len(done)), ("Open requests", len(requests)),
                  ("Earnings", money(sum(r["fare"] for r in done)))])
    left, right = columns(parent, (3, 2))
    f = panel(left)
    heading(app, f, "Available requests", "Available Requests")
    ride_list(app, f, requests[:3])
    chart(panel(right, "This week"), done, True)
    ride_list(app, panel(parent, "Current ride"), [r for r in mine if r["status"] in ACTIVE])


# Function | Displays fleet totals, pending driver reviews and recent bookings.
def admin(app, parent, greeting):
    top = row(parent)
    action(top, "+   New booking", lambda:app.show("Book a Taxi"), side="right")
    label(top, greeting, 18, bold=True).pack(side="left")
    line(parent, "Here’s what’s happening across your fleet today.", 10, MUTED, gap=(0, 16))
    drivers = [p for p in app.people if p["role"] == "Driver"]
    active = sum(r["status"] in ACTIVE for r in app.rides)
    revenue = sum(r["fare"] for r in app.rides if r["paid"])
    stats(parent, [("Customers", len(app.people)-len(drivers)), ("Drivers", len(drivers)),
                  ("Vehicles", len(drivers)), ("Bookings", len(app.rides)), ("Active", active), ("Collected", money(revenue))])
    left, right = columns(parent, (3, 2))
    chart(panel(left, "Booking overview   ·   Last 7 days"), app.rides)
    f = panel(right)
    heading(app, f, "Pending approvals", "Manage Drivers")
    pending = [p for p in drivers if p["approval"] == "Pending" and p["enabled"]]
    if not pending:
        line(f, "No documents awaiting review.", 10, MUTED)
    for p in pending[:4]:
        bar = row(f, pady=4)
        action(bar, "Review", lambda i=p["id"]:app.show("Account", i), "soft", "right")
        label(bar, p["name"], 10, bold=True).pack(side="left")
    f = panel(parent)
    heading(app, f, "Recent bookings", "Manage Bookings")
    ride_list(app, f, app.rides[:5])


# Function | Selects the appropriate dashboard function based on the user's role.
def dashboard(app, parent):
    hour = datetime.now().hour
    part = "morning" if hour<12 else "afternoon" if hour<18 else "evening"
    greeting = "Good "+part+", "+app.user["name"].split()[0]
    {"Customer":customer, "Driver":driver, "Admin":admin}[app.role](app, parent, greeting)
