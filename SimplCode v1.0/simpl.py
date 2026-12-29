"""Simpl Code.  Use:  py simpl.py yourfile.simpl"""
import difflib, importlib, random, re, sys, time
import simpl_draw as art
import simpl_web as web

TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\d+(?:\.\d+)?|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*|\S')
COMPARE = [("is at least", ">="), ("is at most", "<="), ("is more than", ">"),
           ("is less than", "<"), ("is not in", "not in"), ("is not", "!="),
           ("is in", "in"), ("is", "==")]
ADD = [("plus", "+"), ("minus", "-"), ("joined with", "&")]
TIMES = [("times", "*"), ("divided by", "/"), ("remainder of dividing by", "%"), ("to the power of", "**")]


class SimplError(Exception):
    pass


class Value:
    """Reads a Simpl Code value and writes it as Python."""
    def __init__(self, text):
        self.t, self.i = TOKEN.findall(text), 0

    def take(self, phrase):
        words = phrase.split()
        if self.t[self.i:self.i + len(words)] == words:
            self.i += len(words)
            return True
        return False

    def next(self):
        if self.i >= len(self.t):
            raise SimplError("something is missing here")
        self.i += 1
        return self.t[self.i - 1]

    def need(self, word):
        if not self.take(word):
            raise SimplError(f"I expected '{word}' here")

    def chain(self, table, lower):
        left = lower()
        while True:
            for phrase, op in table:
                if self.take(phrase):
                    right = lower()
                    left = f"join({left}, {right})" if op == "&" else f"({left} {op} {right})"
                    break
            else:
                return left

    def expr(self):
        return self.chain([("or", "or")], lambda: self.chain([("and", "and")], self.check))

    def check(self):
        if self.take("not"):
            return f"(not {self.check()})"
        return self.chain(COMPARE, self.sum)

    def sum(self):
        return self.chain(ADD, lambda: self.chain(TIMES, self.one))

    def many(self):
        items = [self.expr()]
        while self.take(","):
            items.append(self.expr())
        return ", ".join(items)

    def one(self):
        if self.take("-"):
            return f"(-{self.one()})"
        if self.take("("):
            inside = self.expr()
            self.need(")")
            return f"({inside})"
        if self.take("empty list"):
            return "[]"
        if self.take("list"):
            return f"[{self.many()}]"
        if self.take("record"):
            return "{}"
        if self.take("length of"):
            return f"len({self.one()})"
        if self.take("item"):
            number = self.one()
            self.need("of")
            return f"item({self.one()}, {number})"
        if self.take("random number from"):
            low = self.sum()
            self.need("to")
            return f"random.randint({low}, {self.sum()})"
        if self.take("result of"):
            name = variable(self.next())
            return f"{name}({self.many() if self.take('with') else ''})"
        for phrase, python in (("pick from", "random.choice"), ("total of", "sum"),
                               ("biggest of", "max"), ("smallest of", "min"),
                               ("keys of", "list"), ("words in", "str.split")):
            if self.take(phrase):
                return f"{python}({self.one()})"
        if self.take("position of"):
            thing = self.one()
            self.need("in")
            return f"({self.one()}.index({thing}) + 1)"
        if self.take("combine"):
            things = self.one()
            self.need("with")
            return f"{self.one()}.join(map(show, {things}))"
        if self.take("swap"):
            old = self.one()
            self.need("for")
            new = self.one()
            self.need("in")
            return f"{self.one()}.replace({old}, {new})"
        if self.take("typed in"):
            return f"art.typed({self.one()})"
        if self.take("web page from"):
            return f"web.page({self.one()})"
        if self.take("read file"):
            return f"read_file({self.one()})"
        for word, python in (("round", "round"), ("uppercase", "str.upper"),
                             ("lowercase", "str.lower"), ("number from", "float"), ("text from", "str")):
            if self.take(word):
                return f"{python}({self.one()})"
        t = self.next()
        if t[0] == '"':
            if self.take("of"):
                return f"{self.one()}[{t}]"
            parts = re.split(r"\{([A-Za-z_]\w*)\}", t[1:-1])
            result = f'"{parts[0]}"'
            for name, after in zip(parts[1::2], parts[2::2]):
                result = f'join(join({result}, v_{name}), "{after}")'
            return result
        if t in ("yes", "no"):
            return str(t == "yes")
        if t[0].isdigit():
            return t
        if t[0].isalpha() or t[0] == "_":
            return variable(t)
        raise SimplError(f"I don't understand '{t}'")


def variable(name):
    return "v_" + name


def value(text):
    reader = Value(text)
    result = reader.many()
    if reader.i < len(reader.t):
        raise SimplError(f"I don't understand '{reader.t[reader.i]}' here")
    return result


V = value
N = variable
RULES = [
    (r"(?:say|show) (.+)", lambda m: f"say({V(m[1])})"),
    (r"ask (.+?) (?:and save )?as (\w+)", lambda m: f"{N(m[2])} = ask({V(m[1])})"),
    (r"set item (.+?) of (\w+) to (.+)", lambda m: f"{N(m[2])}[int({V(m[1])}) - 1] = {V(m[3])}"),
    (r'set ("[^"]*") of (\w+) to (.+)', lambda m: f"{N(m[2])}[{m[1]}] = {V(m[3])}"),
    (r"set (\w+) to (.+)", lambda m: f"{N(m[1])} = {V(m[2])}"),
    (r"add (.+) to (\w+)", lambda m: f"{N(m[2])} = add({N(m[2])}, {V(m[1])})"),
    (r"take (.+) from (\w+)", lambda m: f"{N(m[2])} = remove({N(m[2])}, {V(m[1])})"),
    (r"if it fails", lambda m: "except Exception:"),
    (r"if (.+?)(?: then)?", lambda m: f"if {V(m[1])}:"),
    (r"otherwise if (.+?)(?: then)?", lambda m: f"elif {V(m[1])}:"),
    (r"otherwise", lambda m: "else:"),
    (r"repeat (.+) times", lambda m: f"for _ in range(int({V(m[1])})):"),
    (r"count (\w+) from (.+?) to (.+)", lambda m: f"for {N(m[1])} in range({V(m[2])}, ({V(m[3])}) + 1):"),
    (r"while (.+)", lambda m: f"while {V(m[1])}:"),
    (r"for each (\w+) in (.+)", lambda m: f"for {N(m[1])} in {V(m[2])}:"),
    (r"make (\w+) with (.+)", lambda m: f"def {N(m[1])}({V(m[2])}):"),
    (r"make (\w+)", lambda m: f"def {N(m[1])}():"),
    (r"do ([\w.]+) with (.+)", lambda m: f"{N(m[1])}({V(m[2])})"),
    (r"do ([\w.]+)", lambda m: f"{N(m[1])}()"),
    (r"give back (.+)", lambda m: f"return {V(m[1])}"),
    (r"try", lambda m: "try:"),
    (r"use (\w+)", lambda m: f'{N(m[1])} = importlib.import_module("{m[1]}")'),
    (r"wait (.+) seconds?", lambda m: f"pause({V(m[1])})"),
    (r"save (.+) to file (.+)", lambda m: f"save_file({V(m[2])}, {V(m[1])})"),
    (r"stop", lambda m: "break"),
    (r"shuffle (\w+)", lambda m: f"random.shuffle({N(m[1])})"),
    (r"sort (\w+)", lambda m: f"{N(m[1])}.sort()"),
    (r"reverse (\w+)", lambda m: f"{N(m[1])}.reverse()"),
    (r'include ("[^"]+")', lambda m: f"include({m[1]})"),
    (r"window (?!is |= )(.+?) by (.+?)(?: called (.+))?", lambda m: f"art.window({V(m[1])}, {V(m[2])}{', ' + V(m[3]) if m[3] else ''})"),
    (r"background (?!is |= )(.+)", lambda m: f"art.background({V(m[1])})"),
    (r"colou?r (?!is |= )(.+)", lambda m: f"art.color({V(m[1])})"),
    (r"circle at (.+) size (.+)", lambda m: f"art.circle({V(m[1])}, {V(m[2])})"),
    (r"box at (.+) size (.+)", lambda m: f"art.box({V(m[1])}, {V(m[2])})"),
    (r"line from (.+) to (.+)", lambda m: f"art.line({V(m[1])}, {V(m[2])})"),
    (r"write (.+) at (.+?)(?: size (.+))?", lambda m: f"art.write({V(m[1])}, {V(m[2])}{', ' + V(m[3]) if m[3] else ''})"),
    (r'textbox ("[^"]+") at (.+) size (.+)', lambda m: f"art.textbox({m[1]}, {V(m[2])}, {V(m[3])})"),
    (r'set textbox ("[^"]+") to (.+)', lambda m: f"art.set_textbox({m[1]}, {V(m[2])})"),
    (r'when enter in ("[^"]+") does (\w+)', lambda m: f"art.when_enter({m[1]}, {N(m[2])})"),
    (r'page ("[^"]+") at (.+) size (.+)', lambda m: f"art.page({m[1]}, {V(m[2])}, {V(m[3])})"),
    (r'clear page ("[^"]+")', lambda m: f"art.clear_page({m[1]})"),
    (r'print (.+) on ("[^"]+") linking to (.+) does (\w+)', lambda m: f"art.print_on({m[2]}, {V(m[1])}, '', {V(m[3])}, {N(m[4])})"),
    (r'print (.+) on ("[^"]+") as heading', lambda m: f"art.print_on({m[2]}, {V(m[1])}, 'heading')"),
    (r'print (.+) on ("[^"]+")', lambda m: f"art.print_on({m[2]}, {V(m[1])})"),
    (r"clear screen", lambda m: "art.clear()"),
    (r"button (.+) at (.+) does (\w+)", lambda m: f"art.button({V(m[1])}, {V(m[2])}, {N(m[3])})"),
    (r"when key (.+) does (\w+)", lambda m: f"art.when_key({V(m[1])}, {N(m[2])})"),
    (r"when clicked does (\w+)", lambda m: f"art.when_click({N(m[1])})"),
    (r"every (.+) seconds? do (\w+)", lambda m: f"art.every({V(m[1])}, {N(m[2])})"),
    (r"save picture to (.+)", lambda m: f"art.save_picture({V(m[1])})"),
    (r"skip", lambda m: "continue"),
    (r"(\w+) (?:is|=) (.+)", lambda m: f"{N(m[1])} = {V(m[2])}"),
]
OPENS = ("if ", "repeat ", "count ", "while ", "for each ", "make ", "try")


def translate(source):
    out, blocks = [], []
    source = source.replace("\u201c", '"').replace("\u201d", '"')
    made = set(re.findall(r"(?im)^\s*make (\w+)", source))
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line or line.lower() == "note" or line.lower().startswith(("note ", "#")):
            continue
        first, space, rest = line.partition(" ")
        if first not in made:
            line = first.lower() + space + rest
        try:
            if line == "end":
                if not blocks:
                    raise SimplError("this 'end' has nothing to close")
                blocks.pop()
                continue
            for pattern, build in RULES:
                match = re.fullmatch(pattern, line)
                if match:
                    break
            else:
                word, _, rest = line.partition(" ")
                if word in made:
                    match, build = True, lambda m: f"v_{word}({V(rest) if rest else ''})"
                else:
                    known = "say ask set add take if otherwise repeat count while for make give try end use wait save stop skip window color circle box line write button when every shuffle sort reverse include background clear".split()
                    close = difflib.get_close_matches(word, known, 1)
                    hint = f". Did you mean '{close[0]}'?" if close and close[0] != word else ""
                    raise SimplError("I don't understand this line" + hint)
            middle = line.startswith("otherwise") or line == "if it fails"
            if middle and not blocks:
                raise SimplError("this needs an 'if' or 'try' before it")
            indent = "    " * (len(blocks) - (1 if middle else 0))
            code = build(match)
            out.append((indent + code, number))
            if line.startswith(OPENS) and not middle:
                blocks.append(number)
            if code.endswith(":"):
                out.append((indent + "    pass", number))
        except SimplError as error:
            raise SimplError(f"Line {number}: {error}\n    {line}")
    if blocks:
        raise SimplError(f"Line {blocks[-1]}: this block is missing its 'end'")
    return share_names(out)


def share_names(out):
    """Lets your own commands change names made outside them."""
    change = re.compile(r"\s*(?:for )?(v_\w+) (?:=|in) ")
    top = {m[1] for code, _ in out if not code.startswith(" ") and (m := change.match(code))}
    result = []
    for i, (code, number) in enumerate(out):
        result.append((code, number))
        head = re.match(r"( *)def v_\w+\((.*)\):", code)
        if head:
            inside = set()
            for later, _ in out[i + 1:]:
                if not later.startswith(head[1] + "    "):
                    break
                if m := change.match(later):
                    inside.add(m[1])
            shared = (inside & top) - set(head[2].split(", "))
            if shared:
                result.append((f"{head[1]}    global {', '.join(sorted(shared))}", number))
    return result


def show(x):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, list):
        return ", ".join(map(show, x))
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def ask(question):
    print(show(question), end=" ", flush=True)
    answer = input()
    for kind in (int, float):
        try:
            return kind(answer)
        except ValueError:
            pass
    return answer


def item(things, number):
    if not 1 <= number <= len(things):
        raise IndexError(f"there is no item {number}")
    return things[int(number) - 1]


def remove(target, thing):
    if isinstance(target, list):
        target.remove(thing)
        return target
    return target - thing


def add(target, thing):
    if isinstance(target, list):
        target.append(thing)
        return target
    return target + thing


def read_file(name):
    with open(name, encoding="utf-8") as file:
        return file.read()


def save_file(name, thing):
    with open(name, "w", encoding="utf-8") as file:
        file.write(show(thing))


def pause(seconds):
    if art.root:
        art.pause(seconds)
    else:
        time.sleep(seconds)


def run(source):
    lines = translate(source)
    tools = dict(say=lambda *x: print(*map(show, x), flush=True), ask=ask, item=item, add=add,
                 remove=remove, join=lambda a, b: show(a) + show(b), read_file=read_file,
                 save_file=save_file, random=random, art=art, pause=pause, show=show, web=web, importlib=importlib)
    def include(name):
        with open(name, encoding="utf-8-sig") as file:
            code = "\n".join(c for c, _ in translate(file.read()))
        exec(compile(code, name, "exec"), tools)

    tools["include"] = include
    try:
        exec(compile("\n".join(c for c, _ in lines), "simpl", "exec"), tools)
    except SyntaxError as error:
        raise SimplError(f"Line {lines[error.lineno - 1][1]}: {error.msg}")
    except Exception as error:
        if type(error).__name__ == "TclError" and "destroyed" in str(error):
            return  # the window was closed
        trace, number = error.__traceback__, "?"
        while trace:
            if trace.tb_frame.f_code.co_filename == "simpl":
                number = lines[trace.tb_lineno - 1][1]
            trace = trace.tb_next
        raise SimplError(f"Line {number}: {str(error).replace('v_', '')}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Use: py simpl.py yourfile.simpl")
    try:
        with open(sys.argv[1], encoding="utf-8-sig") as file:
            run(file.read())
        art.stay_open()
    except (SimplError, OSError) as error:
        sys.exit(f"Oops! {error}")
