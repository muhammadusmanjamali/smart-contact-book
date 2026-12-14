
import re
import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk

_PHONE_SEPARATORS = re.compile(r"[\s\-()]")
_PHONE_FORMAT = re.compile(r"\+?[0-9]{7,15}")

def normalize_name(raw):
    name = " ".join((raw or "").split())          
    if not name:
        raise ValueError("Name cannot be empty.")
    return name

def normalize_phone(raw):
    digits = _PHONE_SEPARATORS.sub("", raw or "")  # "0300-123 4567" -> "03001234567"
    if not _PHONE_FORMAT.fullmatch(digits):
        raise ValueError("Phone must be 7 to 15 digits, optionally starting with +.")
    return digits

@dataclass(frozen=True)
class Contact:
    name: str
    phone: str

    def __str__(self):
        return f"{self.name} - {self.phone}"


def _by_name(contact):
    return contact.name.lower(), contact.phone


def _index_letter(name):
    first = name[0].upper()
    return first if first.isalpha() else "#"

class TrieNode:
    __slots__ = ("children", "phones")

    def __init__(self):
        self.children = {}    
        self.phones = set()    

class Trie:
   
    def __init__(self):
        self.root = TrieNode()

    @staticmethod
    def _keys(name):
        text = name.lower()
        return {text[m.start():] for m in re.finditer(r"\S+", text)}

    def insert(self, name, phone):
        for key in self._keys(name):
            node = self.root
            for ch in key:
                node = node.children.setdefault(ch, TrieNode())
                node.phones.add(phone)

    def remove(self, name, phone):
        for key in self._keys(name):
            node, trail = self.root, []
            for ch in key:
                child = node.children.get(ch)
                if child is None:
                    break
                child.phones.discard(phone)
                trail.append((node, ch, child))
                node = child


    
            for parent, ch, child in reversed(trail):
                if child.children or child.phones:
                    break
                del parent.children[ch]

    def search(self, prefix):
        node = self.root
        for ch in " ".join(prefix.lower().split()):
            node = node.children.get(ch)
            if node is None:
                return set()
        return set(node.phones)

class _Link:
    __slots__ = ("key", "prev", "next")

    def __init__(self, key=None):
        self.key = key
        self.prev = self.next = None


class LRUCache:
 

    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self._index = {}
        self._head, self._tail = _Link(), _Link()
        self._head.next, self._tail.prev = self._tail, self._head

    def _unlink(self, link):
        link.prev.next = link.next
        link.next.prev = link.prev

    def _push_front(self, link):
        link.prev, link.next = self._head, self._head.next
        self._head.next.prev = link
        self._head.next = link

    def touch(self, key):
        """Mark `key` as most recently used, adding it if needed."""
        link = self._index.get(key)
        if link is not None:
            self._unlink(link)
        else:
            link = self._index[key] = _Link(key)
        self._push_front(link)
        if len(self._index) > self.capacity:
            oldest = self._tail.prev
            self._unlink(oldest)
            del self._index[oldest.key]

    def discard(self, key):
        link = self._index.pop(key, None)
        if link is not None:
            self._unlink(link)

    def __contains__(self, key):
        return key in self._index

    def __len__(self):
        return len(self._index)

    def __iter__(self):
        """Keys from most to least recently used."""
        link = self._head.next
        while link is not self._tail:
            yield link.key
            link = link.next


class ContactBook:


    def __init__(self, recent_capacity=5):
        self._by_phone = {}
        self._trie = Trie()
        self._recent = LRUCache(recent_capacity)

    def __len__(self):
        return len(self._by_phone)

    def add(self, name, phone):

        name, phone = normalize_name(name), normalize_phone(phone)
        existing = self._by_phone.get(phone)
        if existing is not None:
            raise ValueError(f"{phone} is already saved for {existing.name}.")
        contact = Contact(name, phone)
        self._by_phone[phone] = contact
        self._trie.insert(name, phone)
        return contact

    def lookup(self, phone):
        """Exact phone lookup. A hit counts as a recent access."""
        phone = normalize_phone(phone)
        contact = self._by_phone.get(phone)
        if contact is not None:
            self._recent.touch(phone)
        return contact

    def get(self, phone):
        
        return self._by_phone.get(phone)

    def search_name(self, query):
        
        if not query.strip():
            return self.all_contacts()
        matches = (self._by_phone[p] for p in self._trie.search(query))
        return sorted(matches, key=_by_name)

    def delete(self, phone):
        phone = normalize_phone(phone)
        contact = self._by_phone.pop(phone, None)
        if contact is None:
            return False
        self._trie.remove(contact.name, phone)
        self._recent.discard(phone)
        return True

    def all_contacts(self):
        return sorted(self._by_phone.values(), key=_by_name)

    def recent(self):
        """Most recently viewed contacts first."""
        return [self._by_phone[p] for p in self._recent]

# GUI THEME SELECT 

INK      = "#15161f"   # window
PANEL    = "#1d1f2d"   # cards, table body, status bar
FIELD    = "#2a2d40"   # inputs, table headings, ghost buttons
SELECT   = "#3a3f5c"   # selected rows, hovered buttons
TEXT     = "#ece6d6"   # warm off-white for reading text
MUTED    = "#8b90a8"   # captions and secondary text
BRASS    = "#d9ae62"   # the one accent: primary actions, index letters, focus rings
BRASS_HI = "#e8c382"
ROSE     = "#e58e8e"   # destructive actions and errors
SAGE     = "#9fd0a5"   # success
AMBER    = "#e6c979"   # warnings

SERIF = "Georgia"
SANS = "Segoe UI" if sys.platform.startswith("win") else "Helvetica"

SAMPLE_CONTACTS = [
    ("Sundas Ali", "03001234567"),
    ("Noor Ul Fatyma", "03111234567"),
    ("Hasnain Ali", "03221234567"),
    ("Tahaya", "03331234567"),
    ("Usman Jamali", "03441234567"),
    ("Haseeb Arain", "03551234567"),
]

# GUI

class ContactApp(tk.Tk):
    DEBOUNCE_MS = 120     
    STATUS_MS = 4000     

    def __init__(self):
        super().__init__()
        self.title("Contacts")
        self.geometry("1000x660")
        self.minsize(860, 540)
        self.configure(bg=INK)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.book = ContactBook(recent_capacity=5)
        for name, phone in SAMPLE_CONTACTS:
            self.book.add(name, phone)

        self._refresh_job = None
        self._status_job = None
        self._recent_phones = []

        self._setup_styles()
        self._build_sidebar()
        self._build_main()
        self._build_statusbar()
        self._bind_keys()

        self._refresh_table()
        self._refresh_recent()
        self._status("Tip: Ctrl+F searches. Select rows and press Delete to remove them.", "info")
        self.name_entry.focus_set()

    #styling

    def _setup_styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")   
        s.configure("App.TFrame", background=INK)
        s.configure("Card.TFrame", background=PANEL)

        def button(name, bg, fg, hover):
            s.configure(name, background=bg, foreground=fg, borderwidth=0,
                        focusthickness=0, padding=(14, 8), font=(SANS, 10, "bold"))
            s.map(name, background=[("active", hover), ("pressed", hover)])

        button("Primary.TButton", BRASS, INK, BRASS_HI)
        button("Danger.TButton", ROSE, INK, "#eea8a8")
        button("Ghost.TButton", FIELD, TEXT, SELECT)

        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=TEXT, rowheight=30, borderwidth=0, font=(SANS, 10))
        s.map("Treeview", background=[("selected", SELECT)],
              foreground=[("selected", TEXT)])
        s.configure("Treeview.Heading", background=FIELD, foreground=MUTED, relief="flat",
                    borderwidth=0, padding=(10, 7), font=(SANS, 9, "bold"))
        s.map("Treeview.Heading", background=[("active", SELECT)])
        s.configure("Vertical.TScrollbar", background=FIELD, troughcolor=PANEL,
                    bordercolor=PANEL, arrowcolor=MUTED, lightcolor=FIELD,
                    darkcolor=FIELD, borderwidth=0)
        s.map("Vertical.TScrollbar", background=[("active", SELECT)])

    #layout

    def _card(self, parent, row, title, note):
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 14))
        tk.Label(card, text=title, bg=PANEL, fg=TEXT,
                 font=(SANS, 11, "bold")).pack(anchor="w")
        tk.Label(card, text=note, bg=PANEL, fg=MUTED,
                 font=(SERIF, 9, "italic")).pack(anchor="w")
        return card

    def _field(self, parent, label, var):
        tk.Label(parent, text=label, bg=PANEL, fg=MUTED,
                 font=(SANS, 9)).pack(anchor="w", pady=(12, 3))
        entry = tk.Entry(parent, textvariable=var, width=26, bg=FIELD, fg=TEXT,
                         insertbackground=BRASS, relief="flat", font=(SANS, 10),
                         highlightthickness=1, highlightbackground=FIELD,
                         highlightcolor=BRASS)
        entry.pack(fill="x", ipady=6)
        return entry

    def _build_sidebar(self):
        side = ttk.Frame(self, style="App.TFrame", padding=(20, 20, 10, 10))
        side.grid(row=0, column=0, sticky="ns")

        card = self._card(side, 0, "Add a contact",
                          "Duplicate check runs against the hash map in O(1)")
        self.name_var, self.phone_var = tk.StringVar(), tk.StringVar()
        self.name_entry = self._field(card, "Full name", self.name_var)
        self.phone_entry = self._field(card, "Phone number", self.phone_var)
        self.name_entry.bind("<Return>", lambda _e: self.phone_entry.focus_set())
        self.phone_entry.bind("<Return>", lambda _e: self._add_contact())
        ttk.Button(card, text="Add contact", style="Primary.TButton",
                   command=self._add_contact).pack(fill="x", pady=(14, 0))

        card = self._card(side, 1, "Find by phone",
                          "Hash map lookup, O(1) on average")
        self.find_var = tk.StringVar()
        find_entry = self._field(card, "Phone number", self.find_var)
        find_entry.bind("<Return>", lambda _e: self._find_by_phone())
        ttk.Button(card, text="Find", style="Primary.TButton",
                   command=self._find_by_phone).pack(fill="x", pady=(14, 0))
        self.find_result = tk.Label(card, text="Results appear here.", bg=PANEL, fg=MUTED,
                                    font=(SANS, 9), justify="left", anchor="w",
                                    wraplength=240)
        self.find_result.pack(fill="x", pady=(12, 0))

        card = self._card(side, 2, "Delete by phone",
                          "Removes the contact from every structure")
        self.del_var = tk.StringVar()
        del_entry = self._field(card, "Phone number", self.del_var)
        del_entry.bind("<Return>", lambda _e: self._delete_by_phone())
        ttk.Button(card, text="Delete", style="Danger.TButton",
                   command=self._delete_by_phone).pack(fill="x", pady=(14, 0))

    def _build_main(self):
        main = ttk.Frame(self, style="App.TFrame", padding=(10, 20, 20, 10))
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(2, weight=1)

        # Header
        head = ttk.Frame(main, style="App.TFrame")
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(head, text="Contacts", bg=INK, fg=TEXT,
                 font=(SERIF, 22)).pack(side="left")
        self.count_label = tk.Label(head, text="", bg=INK, fg=MUTED, font=(SANS, 10))
        self.count_label.pack(side="left", padx=(14, 0), pady=(10, 0))

        # Name search
        search = ttk.Frame(main, style="App.TFrame")
        search.grid(row=1, column=0, sticky="ew", pady=(18, 12))
        search.grid_columnconfigure(0, weight=1)
        tk.Label(search, text="Search by name or any word in it. Powered by a trie.",
                 bg=INK, fg=MUTED, font=(SANS, 9)).grid(row=0, column=0, columnspan=2,
                                                        sticky="w", pady=(0, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._schedule_refresh())
        self.search_entry = tk.Entry(search, textvariable=self.search_var, bg=FIELD,
                                     fg=TEXT, insertbackground=BRASS, relief="flat",
                                     font=(SANS, 11), highlightthickness=1,
                                     highlightbackground=FIELD, highlightcolor=BRASS)
        self.search_entry.grid(row=1, column=0, sticky="ew", ipady=7)
        self.search_entry.bind("<Escape>", lambda _e: self._clear_search())
        ttk.Button(search, text="Clear", style="Ghost.TButton",
                   command=self._clear_search).grid(row=1, column=1, padx=(10, 0))

        # Grouped table: contacts are indexed A-Z
        body = ttk.Frame(main, style="App.TFrame")
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(body, columns=("phone",), show="tree headings",
                                 selectmode="extended")
        self.tree.heading("#0", text="Name", anchor="w")
        self.tree.heading("phone", text="Phone", anchor="w")
        self.tree.column("#0", width=300, stretch=True)
        self.tree.column("phone", width=180, stretch=False, anchor="w")
        self.tree.tag_configure("group", foreground=BRASS, font=(SANS, 10, "bold"))
        self.tree.tag_configure("hint", foreground=MUTED)

        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview,
                               style="Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Delete>", lambda _e: self._delete_selected())
        self.tree.bind("<BackSpace>", lambda _e: self._delete_selected())

        # Recently viewed (LRU)
        recent = ttk.Frame(main, style="App.TFrame")
        recent.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        tk.Label(recent, text="Recently viewed", bg=INK, fg=TEXT,
                 font=(SANS, 10, "bold")).pack(anchor="w")
        tk.Label(recent, text="Your last five phone lookups, kept by an LRU cache",
                 bg=INK, fg=MUTED, font=(SERIF, 9, "italic")).pack(anchor="w")
        self.recent_list = tk.Listbox(recent, height=5, bg=PANEL, fg=TEXT,
                                      selectbackground=SELECT, selectforeground=TEXT,
                                      relief="flat", borderwidth=0, highlightthickness=0,
                                      activestyle="none", font=(SANS, 10))
        self.recent_list.pack(fill="x", pady=(8, 0))
        self.recent_list.bind("<<ListboxSelect>>", self._on_recent_pick)

    def _build_statusbar(self):
        bar = tk.Frame(self, bg=PANEL)
        bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.status_label = tk.Label(bar, text="", bg=PANEL, fg=MUTED, font=(SANS, 9),
                                     anchor="w", padx=20, pady=7)
        self.status_label.pack(fill="x")

    def _bind_keys(self):
        self.bind("<Control-f>", lambda _e: self._focus_search())
        self.bind("<Control-n>", lambda _e: self.name_entry.focus_set())

    # ---------- table and recent list ----------

    def _refresh_table(self):
        self._refresh_job = None
        query = self.search_var.get().strip()
        contacts = self.book.search_name(query)
        keep = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())

        if not contacts:
            text = (f"No contacts match '{query}'." if query
                    else "No contacts yet. Add one on the left.")
            self.tree.insert("", "end", iid="hint", text=text, tags=("hint",))
        else:
            groups = {}
            for c in contacts:                       # already sorted by name
                groups.setdefault(_index_letter(c.name), []).append(c)
            for letter, members in groups.items():
                gid = f"letter:{letter}"
                self.tree.insert("", "end", iid=gid, text=letter, open=True,
                                 tags=("group",), values=(f"{len(members)} saved",))
                for c in members:
                    self.tree.insert(gid, "end", iid=c.phone, text=c.name,
                                     values=(c.phone,))

        present = [iid for iid in keep if self.tree.exists(iid)]
        if present:
            self.tree.selection_set(present)

        total = len(self.book)
        if query:
            self.count_label.config(text=f"{len(contacts)} of {total} shown")
        else:
            self.count_label.config(text=f"{total} saved")

    def _refresh_recent(self):
        recent = self.book.recent()
        self._recent_phones = [c.phone for c in recent]
        self.recent_list.delete(0, tk.END)
        if not recent:
            self.recent_list.insert(tk.END, "  Nothing yet. Look up a number to start.")
            self.recent_list.itemconfig(0, fg=MUTED)
            return
        for c in recent:
            self.recent_list.insert(tk.END, f"  {c.name}    {c.phone}")

    def _on_recent_pick(self, _event):
        picked = self.recent_list.curselection()
        self.recent_list.selection_clear(0, tk.END)
        if not picked or picked[0] >= len(self._recent_phones):
            return
        self._reveal(self._recent_phones[picked[0]])

    def _reveal(self, phone):
        """Bring a contact into view and select it, clearing the name filter if it hides it."""
        if self.book.get(phone) is None:
            return
        if not self.tree.exists(phone):
            self.search_var.set("")
            self._refresh_table()
        self.tree.selection_set(phone)
        self.tree.focus(phone)
        self.tree.see(phone)

    def _schedule_refresh(self):
        if self._refresh_job is not None:
            self.after_cancel(self._refresh_job)
        self._refresh_job = self.after(self.DEBOUNCE_MS, self._refresh_table)

    #actions

    def _add_contact(self):
        try:
            contact = self.book.add(self.name_var.get(), self.phone_var.get())
        except ValueError as exc:
            self._status(str(exc), "error")
            return
        self.name_var.set("")
        self.phone_var.set("")
        self._refresh_table()
        self._reveal(contact.phone)
        self._status(f"Added {contact.name}.", "success")
        self.name_entry.focus_set()

    def _find_by_phone(self):
        try:
            contact = self.book.lookup(self.find_var.get())
        except ValueError as exc:
            self._show_find(str(exc), ROSE)
            return
        if contact is None:
            self._show_find("No contact has that number.", ROSE)
            return
        self._show_find(f"{contact.name}\n{contact.phone}", SAGE)
        self._refresh_recent()
        self._reveal(contact.phone)

    def _show_find(self, text, colour):
        self.find_result.config(text=text, fg=colour)

    def _delete_selected(self):
        phones = [iid for iid in self.tree.selection() if self.book.get(iid)]
        if not phones:
            self._status("Select a contact row first, then press Delete.", "warning")
            return
        self._delete(phones)

    def _delete_by_phone(self):
        try:
            phone = normalize_phone(self.del_var.get())
        except ValueError as exc:
            self._status(str(exc), "error")
            return
        if self.book.get(phone) is None:
            self._status("No contact has that number.", "error")
            return
        if self._delete([phone]):
            self.del_var.set("")

    def _delete(self, phones):
        contacts = [self.book.get(p) for p in phones]
        if len(contacts) == 1:
            question = f"Delete {contacts[0].name} ({contacts[0].phone})?"
        else:
            question = f"Delete {len(contacts)} contacts?"
        if not messagebox.askyesno("Delete contact", question, parent=self):
            return False
        for c in contacts:
            self.book.delete(c.phone)
        self._refresh_table()
        self._refresh_recent()
        noun = "contact" if len(contacts) == 1 else "contacts"
        self._status(f"Deleted {len(contacts)} {noun}.", "success")
        return True

    def _clear_search(self):
        self.search_var.set("")
        self.search_entry.focus_set()

    def _focus_search(self):
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    # ---------- status bar ----------

    def _status(self, text, kind="info"):
        colour = {"info": MUTED, "success": SAGE, "warning": AMBER, "error": ROSE}[kind]
        self.status_label.config(text=text, fg=colour)
        if self._status_job is not None:
            self.after_cancel(self._status_job)
        self._status_job = self.after(self.STATUS_MS, self._reset_status)

    def _reset_status(self):
        self._status_job = None
        self.status_label.config(text="Ready.", fg=MUTED)

if __name__ == "__main__":
    ContactApp().mainloop()
