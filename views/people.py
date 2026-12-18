from tkinter import messagebox, simpledialog
from controllers import accounts
from views.ui import *
from views.dashboard import badge


# Function | Displays the driver's location and online status form.
def availability(app, parent):
    f = panel(parent, "Driver availability")
    badge(f, app.user["approval"]).pack(anchor="w")
    location = field(f, "Current location", app.user["location"])
    state = field(f, "Receive new requests", "Online" if app.user["available"] else "Offline", ["Online", "Offline"])
    line(f, "Going offline hides new requests. You can still finish an accepted ride. Your location is entered manually.", 10, MUTED, gap=14, wraplength=530)
    # Callback | Sends the entered location and status to the controller.
    def save():
        accounts.availability(app.uid, location.get(), state.get() == "Online")
        app.show("Dashboard")
    button(f, "Save availability", save).pack(anchor="w")


# Function | Builds the administrator's searchable customer, driver or vehicle list.
def directory(app, parent):
    role = "Customer" if app.page == "Manage Customers" else "Driver"
    f = panel(parent)
    search = field(f, "Search by name, login, phone or vehicle")
    results = row(f, pady=12)
    # Callback | Filters the loaded records as the administrator types.
    def refresh(event=None):
        clear(results)
        count = 0
        for p in app.people:
            if p["role"] != role or search.get().casefold() not in " ".join(map(str, p.values())).casefold():
                continue
            count += 1
            bar = row(results, pady=8)
            action(bar, "Manage", lambda i=p["id"]:app.show("Account", i), "soft", "right")
            if role == "Driver":
                badge(bar, p["approval"]).pack(side="right", padx=8)
            text = p["name"]+"   ·   @"+p["username"]
            if not p["enabled"]:
                text += "   ·   Disabled"
            line(bar, text, 11, bold=True, wraplength=390)
            line(bar, p["email"]+"   ·   "+p["phone"], 9, MUTED)
            if role == "Driver":
                line(bar, f'{p["vehicle"]}   ·   {p["plate"]}   ·   {p["vehicle_type"]}', 10)
            box(results, LINE, height=1).pack(fill="x")
        if not count:
            line(results, "No matching accounts.", 10, MUTED)
    search.bind("<KeyRelease>", refresh)
    refresh()


# Function | Displays vehicle details, document review controls and the resubmission form.
def driver_panel(app, parent, user):
    uid = user["id"]
    f = panel(parent, "Driver and vehicle")
    badge(f, user["approval"]).pack(anchor="w")
    if user["review_note"]:
        line(f, user["review_note"], 10, MUTED, 8, wraplength=520)
    line(f, ("Online" if user["available"] else "Offline")+"   ·   "+(user["location"] or "Location unset"), 10, MUTED, 6)
    line(f, f'Licence {user["licence"]}    ·    {user["vehicle"]}    ·    {user["plate"]}    ·    {user["vehicle_type"]}', 11, bold=True, wraplength=600)
    if user["has_document"]:
        # Callback | Opens the saved licence image in a separate Tkinter window.
        def preview():
            image = tk.PhotoImage(data=accounts.document(app.uid, uid))
            scale = max(1, (image.width()+699)//700, (image.height()+449)//450)
            shown = image.subsample(scale)
            window = tk.Toplevel(app.root)
            window.title("Submitted licence")
            view = tk.Label(window, image=shown)
            view.image = shown
            view.pack()
            window.transient(app.root)
            window.grab_set()
        button(f, "View submitted licence", preview, "soft").pack(anchor="w", pady=8)
    if app.role == "Admin" and user["enabled"]:
        # Callback | Collects the approval decision or rejection reason and sends it for
        # saving.
        def decide(ok):
            note = "" if ok else simpledialog.askstring("Reject documents", "Reason to show the driver")
            if note is None:
                return
            if ok and not messagebox.askyesno("Document review", "Confirm you reviewed the submitted details and image?"):
                return
            accounts.review(app.uid, uid, ok, note)
            app.refresh()
        bar = row(f, pady=8)
        if user["has_document"]:
            action(bar, "Approve", lambda:decide(True))
        action(bar, "Reject", lambda:decide(False), "red")
    if user["enabled"]:
        g = panel(parent, "Update vehicle or resubmit documents")
        entries = car_fields(g, user)
        file = {}
        attachment(g, file)
        line(g, "Submitting takes the driver offline until an admin reviews the details. Leave the file unchanged to reuse the existing image.", 9, MUTED, 10, wraplength=550)
        # Callback | Sends updated vehicle details and an optional replacement image.
        def submit():
            accounts.submit_vehicle(app.uid, uid, {**values(entries), **file})
            app.refresh()
        button(g, "Submit for review", submit, "navy").pack(anchor="w")


# Function | Displays the selected account, contact fields and password controls.
def profile(app, parent):
    user = accounts.details(app.uid, app.target)
    uid = user["id"]
    f = panel(parent, user["name"]+"   ·   "+user["role"])
    line(f, "@"+user["username"]+"   ·   "+("Active account" if user["enabled"] else "Disabled account"), 10, MUTED)
    entries = contact_fields(f, user)
    # Callback | Sends edited contact details to the controller.
    def save():
        accounts.update_contact(app.uid, uid, values(entries))
        app.refresh()
        messagebox.showinfo("Profile", "Contact details saved.")
    bar = row(f, pady=(16, 0))
    action(bar, "Save details", save)
    if app.uid != uid:
        title = "Disable account" if user["enabled"] else "Enable account"
        # Callback | Asks for confirmation before enabling or disabling the account.
        def toggle():
            if messagebox.askyesno(title, title+" for "+user["name"]+"?"):
                accounts.toggle_account(app.uid, uid, not user["enabled"])
                app.refresh()
        action(bar, title, toggle, "soft")
    if user["role"] == "Driver":
        driver_panel(app, parent, user)
    g = panel(parent, "Change password" if uid == app.uid else "Reset account password")
    current = field(g, "Your current password", secret=True)
    a, b = columns(g)
    new = field(a, "New password", secret=True)
    confirm = field(b, "Confirm new password", secret=True)
    # Callback | Submits the current and replacement passwords for validation.
    def change():
        accounts.change_password(app.uid, uid, current.get(), new.get(), confirm.get())
        app.refresh()
        messagebox.showinfo("Password", "Password updated.")
    button(g, "Save password", change, "navy").pack(anchor="w", pady=(14, 0))
