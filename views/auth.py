from tkinter import messagebox
from controllers import accounts
from views.ui import *

REMEMBER = Path.home() / ".quickride_login"


# Function | Builds the shared registration and login layout and returns the form container.
def layout(app, signup):
    clear(app.root)
    app.root.unbind("<Return>")
    left = box(app.root, NAVY, padx=36, pady=26)
    left.place(relwidth=.43, relheight=1)
    brand(left)
    line(left, "Taxi booking system", 20, WHITE, gap=(55, 8))
    line(left, "Book rides and manage your trips.", 11, "#DBE6F0")
    tk.Label(left, image=app.banner, bg=NAVY).pack(expand=True)

    right = box(app.root, WHITE)
    right.place(relx=.43, relwidth=.57, relheight=1)
    page = scroll_area(right, WHITE)
    page.columnconfigure(0, weight=1)
    page.columnconfigure(1, weight=1, minsize=365)
    page.columnconfigure(2, weight=1)
    form = box(page)
    form.grid(row=0, column=1, sticky="ew", pady=(26 if signup else 90, 24))
    line(form, "Create Account" if signup else "Welcome Back!", 23, bold=True)
    line(form, "Enter your details to register with QuickRide." if signup else "Sign in to your account.",
         10, MUTED, gap=(3, 16))
    return form


# Function | Displays the role tabs, login fields and sign-in controls.
def login(app, role=None):
    app.uid = None
    saved = REMEMBER.read_text(encoding="utf8").splitlines() if REMEMBER.exists() else []
    role = role or (saved[0] if len(saved) == 2 and saved[0] in ("Customer", "Driver", "Admin") else "Customer")
    form = layout(app, False)
    tabs = box(form, BG, padx=4, pady=4)
    tabs.pack(fill="x")
    for name in ("Customer", "Driver", "Admin"):
        b = button(tabs, name, lambda r=name: login(app, r), "soft")
        if name == role:
            b.config(bg=WHITE, fg=INK)
        b.pack(side="left", expand=True, fill="x")
    identity = field(form, "Email, username or phone", saved[1] if len(saved) == 2 and saved[0] == role else "")
    password = field(form, "Password", secret=True)
    opts = row(form, pady=10)
    remember = tk.BooleanVar(value=bool(saved))
    tk.Checkbutton(opts, text="Remember login", variable=remember, bg=WHITE, font=(FONT, 9)).pack(side="left")
    tk.Checkbutton(opts, text="Show password", bg=WHITE, font=(FONT, 9),
                   command=lambda: password.config(show="" if password["show"] else "•")).pack(side="left")
    # Callback | Explains how an administrator can reset a password.
    def help_login():
        messagebox.showinfo("Password help", "Ask the administrator to reset your password from your account page. "
                            "For the original demo accounts, see the README. A changed admin password requires the database owner.")
    action(opts, "Forgot password?", help_login, "link", "right")

    # Callback | Reads the login fields, calls the controller and opens the dashboard after
    # success.
    def submit():
        uid = accounts.login(role, identity.get(), password.get())
        if remember.get():
            REMEMBER.write_text(role+"\n"+identity.get().strip(), encoding="utf8")
        elif REMEMBER.exists():
            REMEMBER.unlink()
        app.uid = uid
        app.show("Dashboard")
    button(form, "Login     →", submit).pack(fill="x", ipady=3)
    # A lambda is a short function. This one handles the Enter key and calls submit().
    app.root.bind("<Return>", lambda e: submit())
    if role == "Admin":
        line(form, "Only the database owner can create an administrator.", 9, MUTED, gap=16)
    else:
        button(form, "Create a "+role.lower()+" account", lambda: register(app, role), "link").pack(pady=10)
    identity.focus_set()


# Function | Displays the registration form for customers and drivers.
def register(app, initial):
    form = layout(app, True)
    role = field(form, "Register as", initial, ["Customer", "Driver"])
    fields = contact_fields(form, {})
    fields["username"] = field(form, "Username")
    a, b = columns(form)
    fields["password"] = field(a, "Password (8+ characters)", secret=True)
    fields["confirm"] = field(b, "Confirm password", secret=True)
    extra = box(form)
    car = car_fields(extra, {})
    file = {}
    attachment(extra, file)
    end = box(form)
    end.pack(fill="x")
    # Callback | Shows vehicle fields only when Driver is selected.
    def toggle(event=None):
        if role.get() == "Driver":
            extra.pack(fill="x", before=end)
        else:
            extra.pack_forget()
    role.bind("<<ComboboxSelected>>", toggle)
    toggle()
    agreed = tk.BooleanVar()
    tk.Checkbutton(end, text="I agree to the terms and privacy notice", variable=agreed,
                   bg=WHITE, font=(FONT, 10)).pack(anchor="w", pady=(12, 0))
    # Callback | Opens the classroom demo privacy notice.
    def terms():
        messagebox.showinfo("Demo terms and privacy", "QuickRide is a classroom simulation. No real rides or charges "
                            "are arranged. Use fictional details and images. Account, document and ride data stay in "
                            "the configured MySQL database. Administrators can review them.")
    button(end, "Read terms and privacy notice", terms, "link").pack(anchor="w")
    # Callback | Collects form values, checks consent and sends the account details to the
    # controller.
    def submit():
        if not agreed.get():
            raise ValueError("Read and accept the terms to register.")
        data = {**values(fields), **values(car), **file}
        accounts.register(role.get(), data)
        messagebox.showinfo("Account created", "Sign in to continue." + (
            " An admin must approve your documents before you can go online." if role.get() == "Driver" else ""))
        login(app, role.get())
    button(end, "Register     →", submit).pack(fill="x", pady=7)
    button(end, "Back to Login", lambda: login(app, role.get()), "link").pack()
