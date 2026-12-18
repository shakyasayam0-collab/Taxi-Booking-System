import tkinter as tk
from tkinter import ttk, filedialog
from pathlib import Path
from controllers.accounts import name_characters

NAVY = "#203E59"
INK = "#142A40"
GOLD = "#E7B451"
MUTED = "#52697D"
BG = "#F4F6FA"
WHITE = "#FFFFFF"
LINE = "#DFE6EE"
BLUE = "#E9F2FB"
GREEN = "#087B60"
RED = "#AB3542"
FONT = "Segoe UI"
ROOT = Path(__file__).resolve().parents[1]


# Function | Calls destroy() on child widgets to clear the screen. Database records are
# unaffected.
def clear(widget):
    for child in widget.winfo_children():
        child.destroy()


# Function | Creates and returns a Frame object to hold other widgets.
def box(parent, bg=None, **options):
    return tk.Frame(parent, bg=bg or parent["bg"], **options)


# Function | Creates a frame and uses pack() to stretch it across its parent.
def row(parent, **pack):
    f = box(parent)
    f.pack(fill="x", **pack)
    return f


# Function | Creates a Label object. The caller chooses where to display it.
def label(parent, text, size=10, color=INK, bold=False, **options):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, anchor="w",
                    justify="left", font=(FONT, size, "bold" if bold else "normal"),
                    padx=0, pady=1, **options)


# Function | Creates a label and immediately places it in the layout.
def line(parent, text, size=10, color=INK, bold=False, gap=0, **options):
    w = label(parent, text, size, color, bold, **options)
    w.pack(fill="x", pady=gap)
    return w


# Function | Creates a bordered frame used to group related information.
def card(parent, pad=18):
    return box(parent, WHITE, padx=pad, pady=pad, highlightthickness=1, highlightbackground=LINE)


# Function | Adds an optional title to a card and places it on the page.
def panel(parent, title="", pad=18):
    f = card(parent, pad)
    f.pack(fill="x", pady=(0, 16))
    if title:
        line(f, title, 13, bold=True, gap=(0, 10))
    return f


# Function | Creates a Button object. Tkinter runs the supplied command when the user clicks
# it.
def button(parent, text, command, kind="gold"):
    colors = {"gold": (GOLD, INK, "#EAC477"), "navy": (NAVY, WHITE, "#315674"),
              "soft": (BG, NAVY, BLUE), "red": ("#FCEAED", RED, "#FAD9DC"),
              "link": (parent["bg"], NAVY, BG),
              "side": (NAVY, "#E1ECF7", "#30506D"), "selected": ("#33526E", WHITE, "#33526E")}
    bg, fg, hover = colors[kind]
    return tk.Button(parent, text=text, command=command, bg=bg, fg=fg, cursor="hand2",
                     activebackground=hover, activeforeground=fg, relief="flat", bd=0,
                     highlightthickness=0, padx=14, pady=8, font=(FONT, 10, "bold"))


# Function | Creates a button and packs it on the chosen side of its parent.
def action(parent, text, command, kind="gold", side="left"):
    b = button(parent, text, command, kind)
    b.pack(side=side, padx=(0, 7))
    return b


# Function | Returns an Entry for typed input or a Combobox for a fixed set of choices.
def field(parent, title, value="", choices=None, secret=False):
    line(parent, title, 9, bold=True, gap=(7, 4))
    if choices is not None:
        entry = ttk.Combobox(parent, values=choices, state="readonly", font=(FONT, 10), width=12)
        entry.set(value or choices[0])
        entry.pack(fill="x", ipady=5)
    else:
        border = box(parent, WHITE, highlightthickness=1, highlightbackground="#CCD7E1")
        border.pack(fill="x")
        entry = tk.Entry(border, font=(FONT, 11), relief="flat", bd=0, width=12,
                         fg=INK, bg=WHITE, show="•" if secret else "")
        entry.insert(0, value or "")
        entry.pack(fill="x", padx=10, pady=7)
        entry.bind("<FocusIn>", lambda e: border.config(highlightbackground=GOLD))
        entry.bind("<FocusOut>", lambda e: border.config(highlightbackground="#CCD7E1"))
    return entry


# Function | Uses grid() to arrange frames side by side and returns those frames.
def columns(parent, weights=(1, 1), gap=12):
    container = row(parent)
    result = []
    for i, weight in enumerate(weights):
        container.columnconfigure(i, weight=weight, uniform="cols")
        f = box(container)
        f.grid(row=0, column=i, sticky="nsew", padx=(gap if i else 0, 0))
        result.append(f)
    return result


# Function | Calls get() on each input and builds a dictionary of form values.
def values(entries):
    # Both Entry and Combobox objects support get(), so this loop can read either widget the
    # same way.
    return {key: widget.get() for key, widget in entries.items()}


# Function | Builds the shared name, email, phone and address inputs.
def contact_fields(parent, data):
    a, b = columns(parent)
    name = field(a, "Full name (letters and spaces)", data.get("name"))

    # Callback | Checks the proposed full name on each edit and allows deletion to fix
    # mistakes.
    def allow_edit(action, text):
        # Always allow deletion so an old invalid name can be corrected.
        return action == "0" or name_characters(text)

    # Tkinter passes the edit type (%d) and proposed text (%P) to allow_edit before accepting
    # the change.
    name.config(validate="key", validatecommand=(name.register(allow_edit), "%d", "%P"))
    return {"name": name,
            "email": field(b, "Email address", data.get("email")),
            "phone": field(parent, "Phone number", data.get("phone")),
            "address": field(parent, "Address", data.get("address"))}


# Function | Builds the shared driver and vehicle inputs.
def car_fields(parent, data):
    a, b = columns(parent)
    return {"vehicle_type": field(a, "Vehicle type", data.get("vehicle_type"), ["Standard", "Comfort", "XL"]),
            "vehicle": field(b, "Make and model", data.get("vehicle")),
            "plate": field(a, "Plate number", data.get("plate")),
            "licence": field(b, "Licence number", data.get("licence"))}


# Function | Adds a file picker for the licence image.
def attachment(parent, data):
    name = line(parent, "Use a fictional licence image (PNG, up to 2 MB).", 9, MUTED, gap=(10, 2))

    # Callback | Checks the selected PNG and keeps its bytes until the form is submitted.
    def choose():
        path = filedialog.askopenfilename(filetypes=[("PNG image", "*.png")])
        if path:
            raw = Path(path).read_bytes()
            if len(raw) > 2_000_000 or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Select a PNG file up to 2 MB.")
            if max(int.from_bytes(raw[i:i+4], "big") for i in (16, 20)) > 4000:
                raise ValueError("Choose an image up to 4000 pixels on each side.")
            tk.PhotoImage(data=raw)
            data["document"] = raw
            name.config(text=Path(path).name)
    button(parent, "Choose licence image", choose, "soft").pack(anchor="w")


# Function | Displays the QuickRide name in the navigation area.
def brand(parent):
    f = row(parent, pady=(0, 16))
    label(f, "Quick", 17, WHITE, True).pack(side="left")
    label(f, "Ride", 17, GOLD, True).pack(side="left")


# Function | Creates a scrollable page and returns the frame where other widgets are placed.
def scroll_area(parent, bg):
    canvas = tk.Canvas(parent, bg=bg, highlightthickness=0, width=1, height=1)
    bar = ttk.Scrollbar(parent, command=canvas.yview)
    canvas.pack(side="left", expand=True, fill="both")
    content = box(canvas, bg)
    window = canvas.create_window(0, 0, window=content, anchor="nw")

    # Callback | Adjusts the page width and shows a scrollbar only when the content is too
    # tall.
    def resize(event=None):
        height = content.winfo_reqheight()
        if event and event.widget == canvas:
            canvas.itemconfigure(window, width=event.width)
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), height))
        if height > canvas.winfo_height():
            if not bar.winfo_manager():
                bar.pack(side="right", fill="y")
        else:
            bar.pack_forget()
            canvas.yview_moveto(0)

    canvas.config(yscrollcommand=bar.set)
    canvas.bind("<Configure>", resize)
    content.bind("<Configure>", resize)
    canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta/120), "units")
                    if canvas.winfo_exists() and content.winfo_reqheight()>canvas.winfo_height() else None)
    # Callback | Scrolls the page when keyboard navigation moves to a control outside the
    # visible area.
    def focus(event):
        w = event.widget
        if str(w).startswith(str(content)) and isinstance(w, (tk.Entry, ttk.Combobox, tk.Button)):
            y = w.winfo_rooty() - canvas.winfo_rooty()
            if y < 0 or y + w.winfo_height() > canvas.winfo_height():
                top = w.winfo_rooty() - content.winfo_rooty()
                canvas.yview_moveto(max(0, top-90)/max(1, content.winfo_reqheight()))
    canvas.bind_all("<FocusIn>", focus)
    return content
