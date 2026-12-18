import tkinter as tk
from tkinter import messagebox
import traceback
import mysql.connector

from controllers import rides
from views import auth, dashboard, people, trips
from views.ui import ROOT, NAVY, BG, WHITE, MUTED, GOLD, box, row, line, label, button, brand, clear, scroll_area

MENUS = {
    "Customer": ["Dashboard", "Book a Taxi", "My Bookings", "Booking History", "My Profile"],
    "Driver": ["Dashboard", "Available Requests", "My Rides", "Ride History", "Availability", "My Profile"],
    "Admin": ["Dashboard", "Manage Customers", "Manage Drivers", "Manage Vehicles", "Manage Bookings",
              "Payments", "Reports", "Settings"]
}
PAGES = {
    "Dashboard": dashboard.dashboard, "Book a Taxi": trips.booking, "Ride details": trips.detail,
    "Reports": trips.reports, "Availability": people.availability, "My Profile": people.profile,
    "Settings": people.profile, "Account": people.profile, "Manage Customers": people.directory,
    "Manage Drivers": people.directory, "Manage Vehicles": people.directory
}


# Class | OOP class. Groups the current session, window and navigation methods in one place.
class QuickRide:
    # Instance method | Initializer. Python calls this when a QuickRide object is created.
    # self refers to that object.
    def __init__(self, root):
        # Instance attribute. Other methods use self.root to access this same window.
        self.root = root
        root.title("QuickRide   |   Taxi Booking System")
        root.geometry("1180x740")
        root.minsize(980, 620)
        root.report_callback_exception = self.error
        self.taxi = tk.PhotoImage(file=str(ROOT/"assets"/"taxi.png"))
        self.banner = self.taxi.subsample(5)
        self.uid = None
        auth.login(self)

    # Instance method | Handles errors from Tkinter callbacks and displays a message to the
    # user.
    def error(self, kind, error, tb):
        if isinstance(error, mysql.connector.IntegrityError):
            message = "That username, phone, email, plate or licence may already be registered. Check your details."
        elif isinstance(error, mysql.connector.Error):
            message = f"MySQL error {error.errno}. Check database.ini, the server and schema.sql.\n\n{error.msg}"
        else:
            message = str(error)
            if not isinstance(error, (ValueError, OSError)):
                traceback.print_exception(kind, error, tb)
        messagebox.showerror("QuickRide", message)

    # Instance method | Reopens the current page and reads fresh data using the same object.
    def refresh(self):
        # Instance method call. self supplies the current object automatically.
        self.show(self.page, self.target)

    # Instance method | Loads the signed-in user's data, builds the menu and displays the
    # selected view.
    def show(self, page, target=None):
        # MVC. The controller supplies the data that the selected view will display.
        self.user, self.rides, self.people = rides.dashboard(self.uid)
        self.role = self.user["role"]
        self.page, self.target = page, target
        self.root.unbind("<Return>")
        clear(self.root)
        side = box(self.root, NAVY, width=214)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = box(side, padx=18, pady=19)
        logo.pack(fill="x")
        brand(logo)
        portal = {"Customer":"PASSENGER", "Driver":"DRIVER", "Admin":"OPERATIONS"}[self.role]
        line(logo, portal+" PORTAL", 8, "#B9CFE0", True, (18, 0))
        for name in MENUS[self.role]:
            bar = row(side, pady=2)
            if name == page:
                box(bar, GOLD, width=4).pack(side="right", fill="y")
            b = button(bar, name, lambda n=name:self.show(n), "selected" if name == page else "side")
            b.config(anchor="w", padx=18, pady=11)
            b.pack(fill="x")
        button(side, "Log out", lambda:auth.login(self, self.role), "side").pack(side="bottom", fill="x", pady=15)
        button(side, "Help", self.help, "side").pack(side="bottom", fill="x")
        right = box(self.root, BG)
        right.pack(expand=True, fill="both")
        head = box(right, WHITE, padx=24, pady=12)
        head.pack(fill="x")
        profile = "Settings" if self.role == "Admin" else "My Profile"
        button(head, self.user["name"]+"   ▾", lambda:self.show(profile), "soft").pack(side="right")
        button(head, "Refresh", self.refresh, "soft").pack(side="right", padx=12)
        line(head, "QuickRide   /   "+self.role, 8, MUTED)
        line(head, page, 17, bold=True)
        self.body = box(scroll_area(right, BG), padx=22, pady=20)
        self.body.pack(fill="both", expand=True)
        # Look up a view function by page name, then call it with this app and its content
        # frame.
        PAGES.get(page, trips.listing)(self, self.body)

    # Instance method | Displays instructions for demonstrating a trip.
    def help(self):
        messagebox.showinfo("QuickRide help", "Book a Standard taxi as a customer. Sign in as the online demo driver "
            "to accept, start and complete it. An admin can record payment.\n\nUse Refresh after changes in another "
            "window. Refreshing clears unsaved edits. See README.md for setup and demo logins.")


if __name__ == "__main__":
    # OOP object creation. Tk() creates the main window object.
    root = tk.Tk()
    # OOP instantiation. This creates the application object and calls QuickRide.__init__().
    QuickRide(root)
    # Tkinter method. Wait for events such as button clicks and run the matching callbacks.
    root.mainloop()
