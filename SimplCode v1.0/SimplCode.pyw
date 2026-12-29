import os, queue, subprocess, sys, tempfile, threading
import tkinter as tk
from tkinter import filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
START = 'ask "What is your name?" as name\nsay "Hello {name}!"\n'


class App:
    def __init__(self, root):
        self.root, self.path, self.process, self.messages = root, None, None, queue.Queue()
        root.geometry("850x650")
        bar = tk.Frame(root)
        bar.pack(fill="x")
        for label, action in (("▶ Run (F5)", self.run), ("■ Stop", self.stop), ("New", self.new),
                              ("Open", self.open), ("Save", self.save)):
            tk.Button(bar, text=label, command=action, padx=10).pack(side="left", padx=2, pady=4)
        self.code = tk.Text(root, font=("Consolas", 13), undo=True, wrap="none", height=18)
        self.code.pack(fill="both", expand=True)
        self.out = tk.Text(root, font=("Consolas", 12), height=10, bg="#1e1e1e", fg="#eeeeee", state="disabled")
        self.out.pack(fill="both")
        tk.Label(root, text="Type your answer here and press Enter:").pack(anchor="w")
        self.entry = tk.Entry(root, font=("Consolas", 12))
        self.entry.pack(fill="x")
        self.entry.bind("<Return>", self.answer)
        root.bind("<F5>", lambda e: self.run())
        root.bind("<Control-s>", lambda e: self.save())
        self.code.bind("<Return>", self.indent)
        self.code.bind("<Tab>", lambda e: (self.code.insert("insert", "    "), "break")[1])
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.load(START, None)
        self.poll()

    def load(self, text, path):
        self.path = path
        self.code.delete("1.0", "end")
        self.code.insert("1.0", text)
        self.code.edit_reset()
        self.code.edit_modified(False)
        self.root.title("Simpl Code - " + (os.path.basename(path) if path else "new program"))

    def safe(self):
        return not self.code.edit_modified() or messagebox.askyesno("Simpl Code", "Throw away unsaved changes?")

    def new(self):
        if self.safe():
            self.load("", None)

    def open(self):
        if self.safe():
            path = filedialog.askopenfilename(filetypes=[("Simpl Code", "*.simpl")])
            if path:
                with open(path, encoding="utf-8-sig") as file:
                    self.load(file.read(), path)

    def save(self):
        path = self.path or filedialog.asksaveasfilename(defaultextension=".simpl", filetypes=[("Simpl Code", "*.simpl")])
        if path:
            with open(path, "w", encoding="utf-8") as file:
                file.write(self.code.get("1.0", "end-1c"))
            self.path = path
            self.code.edit_modified(False)
            self.root.title("Simpl Code - " + os.path.basename(path))

    def indent(self, event):
        line = self.code.get("insert linestart", "insert")
        spaces = len(line) - len(line.lstrip(" "))
        if line.strip().startswith(("if ", "otherwise", "repeat ", "count ", "while ", "for each ", "make ", "try")):
            spaces += 4
        self.code.insert("insert", "\n" + " " * spaces)
        self.code.see("insert")
        return "break"

    def write(self, text):
        self.out.config(state="normal")
        self.out.insert("end", text)
        self.out.see("end")
        self.out.config(state="disabled")

    def run(self):
        self.stop()
        self.messages = queue.Queue()
        self.out.config(state="normal")
        self.out.delete("1.0", "end")
        self.out.config(state="disabled")
        temp = os.path.join(tempfile.gettempdir(), "simpl_run.simpl")
        with open(temp, "w", encoding="utf-8") as file:
            file.write(self.code.get("1.0", "end-1c"))
        python = sys.executable.replace("pythonw", "python")
        self.process = subprocess.Popen(
            [python, "-u", os.path.join(HERE, "simpl.py"), temp],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            cwd=os.path.dirname(self.path) if self.path else HERE,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self.listen, args=(self.process, self.messages), daemon=True).start()
        self.entry.focus()

    def listen(self, process, messages):
        while data := process.stdout.read1(4096):
            messages.put(data.decode("utf-8", "replace").replace("\r", ""))
        messages.put("\n--- finished ---\n")

    def poll(self):
        for _ in range(100):
            if self.messages.empty():
                break
            self.write(self.messages.get())
        self.root.after(50, self.poll)

    def answer(self, event):
        text = self.entry.get()
        if self.process and self.process.poll() is None:
            self.process.stdin.write((text + "\n").encode("utf-8"))
            self.process.stdin.flush()
            self.write(text + "\n")
            self.entry.delete(0, "end")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.kill()

    def close(self):
        if self.safe():
            self.stop()
            self.root.destroy()


root = tk.Tk()
App(root)
root.mainloop()
