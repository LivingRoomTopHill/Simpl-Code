"""Windows and pictures for Simpl Code."""
import html, tkinter as tk

root = canvas = None
ink, paper, size = "black", "white", (600, 400)
shapes = []  # remembered for saving as a picture


def window(width=600, height=400, title="Simpl Code"):
    global root, canvas, size
    size = (int(width), int(height))
    if root is None:
        root = tk.Tk()
        root.report_callback_exception = lambda kind, error, trace: print(f"Oops! {str(error).replace('v_', '')}", flush=True)
        canvas = tk.Canvas(root, highlightthickness=0, bg=paper)
        canvas.pack()
    root.title(title)
    canvas.config(width=size[0], height=size[1])
    root.update()


def need():
    if root is None:
        window()


def color(name):
    global ink
    ink = name


def background(name):
    global paper
    need()
    paper = name
    canvas.config(bg=name)


def draw(kind, *points, **extra):
    need()
    getattr(canvas, "create_" + kind)(*points, **extra)
    shapes.append((kind, points, extra))


def circle(x, y, r):
    draw("oval", x - r, y - r, x + r, y + r, fill=ink, outline=ink)


def box(x, y, w, h):
    draw("rectangle", x, y, x + w, y + h, fill=ink, outline=ink)


def line(a, b, c, d):
    draw("line", a, b, c, d, fill=ink, width=3)


def write(text, x, y, big=16):
    draw("text", x, y, text=str(text), fill=ink, font=("Arial", int(big)))


def clear():
    need()
    canvas.delete("all")
    shapes.clear()


def button(label, x, y, action):
    need()
    canvas.create_window(x, y, window=tk.Button(canvas, text=label, command=action))


def when_key(key, action):
    need()
    names = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "space": "space"}
    root.bind(f"<KeyPress-{names.get(key, key)}>", lambda event: action())
    root.focus_force()


def when_click(action):
    need()
    canvas.bind("<Button-1>", lambda event: action(event.x, event.y))


def every(seconds, action):
    need()
    def tick():
        action()
        root.after(int(seconds * 1000), tick)
    root.after(int(seconds * 1000), tick)


def pause(seconds):
    root.update()
    root.after(int(seconds * 1000))
    root.update()


def save_picture(name):
    """Saves the shapes as an SVG picture (opens in any web browser)."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size[0]}" height="{size[1]}">',
             f'<rect width="100%" height="100%" fill="{paper}"/>']
    for kind, p, e in shapes:
        fill = e["fill"]
        if kind == "oval":
            parts.append(f'<circle cx="{(p[0]+p[2])/2}" cy="{(p[1]+p[3])/2}" r="{(p[2]-p[0])/2}" fill="{fill}"/>')
        elif kind == "rectangle":
            parts.append(f'<rect x="{p[0]}" y="{p[1]}" width="{p[2]-p[0]}" height="{p[3]-p[1]}" fill="{fill}"/>')
        elif kind == "line":
            parts.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{p[2]}" y2="{p[3]}" stroke="{fill}" stroke-width="3"/>')
        else:
            parts.append(f'<text x="{p[0]}" y="{p[1]}" fill="{fill}" font-family="Arial" font-size="{e["font"][1]*1.33:.0f}" text-anchor="middle" dominant-baseline="middle">{html.escape(e["text"])}</text>')
    with open(name, "w", encoding="utf-8") as file:
        file.write("\n".join(parts + ["</svg>"]))


def stay_open():
    if root is not None:
        root.mainloop()


widgets = {}


def textbox(name, x, y, width):
    need()
    widgets[name] = tk.Entry(canvas, font=("Arial", 11))
    canvas.create_window(x, y, window=widgets[name], anchor="nw", width=width)


def typed(name):
    return widgets[name].get()


def set_textbox(name, text):
    widgets[name].delete(0, "end")
    widgets[name].insert(0, str(text))
    root.update_idletasks()


def when_enter(name, action):
    widgets[name].bind("<Return>", lambda event: action())


def page(name, x, y, width, height):
    need()
    frame = tk.Frame(canvas, bd=2, relief="sunken")
    text = tk.Text(frame, wrap="word", font=("Times New Roman", 12), bg="white", fg="black", padx=8, state="disabled")
    bar = tk.Scrollbar(frame, command=text.yview)
    text.config(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    text.pack(fill="both", expand=True)
    text.tag_config("heading", font=("Times New Roman", 18, "bold"))
    widgets[name] = text
    canvas.create_window(x, y, window=frame, anchor="nw", width=width, height=height)


def clear_page(name):
    text = widgets[name]
    text.config(state="normal")
    text.delete("1.0", "end")
    text.config(state="disabled")


def print_on(name, words, style="", url=None, action=None):
    text = widgets[name]
    tags = [style] if style else []
    if url:
        tag = f"link{len(text.tag_names())}"
        text.tag_config(tag, foreground="blue", underline=True)
        text.tag_bind(tag, "<Button-1>", lambda event: action(url))
        text.tag_bind(tag, "<Enter>", lambda event: text.config(cursor="hand2"))
        text.tag_bind(tag, "<Leave>", lambda event: text.config(cursor=""))
        tags.append(tag)
    text.config(state="normal")
    text.insert("end", str(words), tuple(tags))
    text.config(state="disabled")
