import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import xml.etree.ElementTree as ET
import os, uuid, datetime
import qrcode
from PIL import Image, ImageTk
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

# ---------------- XML Manager ----------------
class XMLManager:
    def __init__(self, filename="visitors.xml"):
        self.filename = filename
        if not os.path.exists(self.filename):
            root = ET.Element("visitors")
            tree = ET.ElementTree(root)
            tree.write(self.filename)

    def _get_tree_root(self):
        tree = ET.parse(self.filename)
        return tree, tree.getroot()

    def add_visitor(self, data):
        tree, root = self._get_tree_root()
        visitor = ET.SubElement(root, "visitor", id=str(uuid.uuid4()))
        for key, val in data.items():
            ET.SubElement(visitor, key).text = val
        tree.write(self.filename)

    def get_all(self):
        tree, root = self._get_tree_root()
        return [child for child in root]

    def search(self, field, value):
        results = []
        for visitor in self.get_all():
            el = visitor.find(field)
            if el is not None and el.text and value.lower() in el.text.lower():
                results.append(visitor)
        return results

    def delete(self, visitor_id):
        tree, root = self._get_tree_root()
        for visitor in root.findall("visitor"):
            if visitor.attrib.get("id") == visitor_id:
                root.remove(visitor)
        tree.write(self.filename)

# ---------------- Utility Functions ----------------
def generate_qr(data, filename="qr.png"):
    img = qrcode.make(data)
    img.save(filename)
    return filename

def generate_pdf(visitor, qr_file, filename="gatepass.pdf"):
    c = canvas.Canvas(filename, pagesize=letter)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(200, 750, "Visitor Gate Pass")

    c.setFont("Helvetica", 12)
    y = 700
    for elem in visitor:
        text = elem.text if elem.text is not None else ""
        c.drawString(100, y, f"{elem.tag.capitalize()}: {text}")
        y -= 20

    try:
        c.drawImage(qr_file, 400, 600, width=150, height=150)
    except Exception:
        pass
    c.save()
    return filename

def get_text(elem, tag):
    """Safe helper: returns text of tag or empty string if missing."""
    if elem is None:
        return ""
    child = elem.find(tag)
    if child is None or child.text is None:
        return ""
    return child.text

# ---------------- GUI App ----------------
class GatePassApp:
    def __init__(self, master):
        self.master = master
        master.title("Visitors Gate Pass Management System")
        master.geometry("1000x600")
        master.configure(bg="light grey")  # ✅ Main background

        self.xmlm = XMLManager()

        # Left frame - form
        left = tk.Frame(master, padx=10, pady=10, bg="light grey")   # ✅ bg added
        left.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(left, text='Add Visitor', font=('Arial', 14, 'bold'),
                 bg="light grey").grid(row=0, column=0, columnspan=2, pady=(0,10))

        self.entries = {}
        fields = ['Name','Contact','Address','Purpose','Host','Vehicle No','Photo Path']
        for i, f in enumerate(fields):
            tk.Label(left, text=f+':', bg="light grey").grid(row=i+1, column=0, sticky=tk.W)
            e = tk.Entry(left, width=30)
            e.grid(row=i+1, column=1, pady=3, sticky=tk.W)
            # store keys as lowercase without spaces to match XML tags
            self.entries[f.lower().replace(' ', '_')] = e

        btn_photo = tk.Button(left, text='Browse Photo', command=self.browse_photo,
                              bg="#3498db", fg="white", activebackground="#2980b9")
        btn_photo.grid(row=7, column=2, padx=(5,0))

        tk.Button(left, text='Add Visitor', command=self.add_visitor,
                  bg="#2ecc71", fg="white", activebackground="#27ae60").grid(row=8, column=0, columnspan=2, pady=(8,10))

        tk.Label(left, text='Search', font=('Arial', 12, 'bold'),
                 bg="light grey").grid(row=9, column=0, columnspan=2, pady=(10,5))
        tk.Label(left, text='Name contains:', bg="light grey").grid(row=10, column=0, sticky=tk.W)
        self.search_name = tk.Entry(left, width=25)
        self.search_name.grid(row=10, column=1, pady=3)

        tk.Label(left, text='Host contains:', bg="light grey").grid(row=11, column=0, sticky=tk.W)
        self.search_host = tk.Entry(left, width=25)
        self.search_host.grid(row=11, column=1, pady=3)

        tk.Button(left, text='Search', command=self.search_visitors,
                  bg="#f39c12", fg="white", activebackground="#e67e22").grid(row=12, column=0, columnspan=2, pady=(8,10))

        tk.Button(left, text='Refresh List', command=self.refresh_list,
                  bg="#9b59b6", fg="white", activebackground="#8e44ad").grid(row=13, column=0, columnspan=2, pady=5)

        # Right frame - visitor list
        right = tk.Frame(master, padx=10, pady=10, bg="light grey")  # ✅ bg added
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(right, columns=('Name','Contact','Purpose','Host','Date'), show='headings')
        for col in ('Name','Contact','Purpose','Host','Date'):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=150, anchor='center')
        self.tree.pack(fill=tk.BOTH, expand=True)

        btn_frame = tk.Frame(right, bg="light grey")
        btn_frame.pack(fill=tk.X, pady=(8,0))
        tk.Button(btn_frame, text='Generate Pass', command=self.generate_pass,
                  bg="#2980b9", fg="white", activebackground="#1f6391").pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text='Delete Visitor', command=self.delete_visitor,
                  bg="#e74c3c", fg="white", activebackground="#c0392b").pack(side=tk.LEFT, padx=5, pady=5)

        self.refresh_list()

    def browse_photo(self):
        file = filedialog.askopenfilename(title="Select Photo", filetypes=[("Image Files","*.png;*.jpg;*.jpeg")])
        if file:
            self.entries['photo_path'].delete(0, tk.END)
            self.entries['photo_path'].insert(0, file)

    def add_visitor(self):
        # ensure we always write consistent tags (even if empty)
        data = {}
        for key, widget in self.entries.items():
            val = widget.get().strip()
            # map field names to XML tag names used elsewhere
            data[key] = val
        # add date field (consistent tag name 'date')
        data['date'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # minimal validation
        if not data.get('name') or not data.get('contact'):
            messagebox.showerror("Error","Name and Contact required")
            return
        self.xmlm.add_visitor(data)
        self.refresh_list()
        messagebox.showinfo("Success","Visitor added successfully")
        # clear form
        for w in self.entries.values():
            w.delete(0, tk.END)

    def refresh_list(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        visitors = self.xmlm.get_all()
        for v in visitors:
            # safe reading of tags
            name = get_text(v, 'name')
            contact = get_text(v, 'contact')
            purpose = get_text(v, 'purpose')
            host = get_text(v, 'host')
            date = get_text(v, 'date')
            self.tree.insert("", tk.END, iid=v.attrib.get('id', str(uuid.uuid4())),
                             values=(name, contact, purpose, host, date))

    def search_visitors(self):
        name = self.search_name.get().strip()
        host = self.search_host.get().strip()
        results = []
        # collect unique results
        seen = set()
        if name:
            for v in self.xmlm.search('name', name):
                vid = v.attrib.get('id')
                if vid not in seen:
                    results.append(v); seen.add(vid)
        if host:
            for v in self.xmlm.search('host', host):
                vid = v.attrib.get('id')
                if vid not in seen:
                    results.append(v); seen.add(vid)

        if not results:
            messagebox.showinfo("No results","No visitors found")
            return

        for row in self.tree.get_children():
            self.tree.delete(row)
        for v in results:
            name = get_text(v, 'name')
            contact = get_text(v, 'contact')
            purpose = get_text(v, 'purpose')
            host = get_text(v, 'host')
            date = get_text(v, 'date')
            self.tree.insert("", tk.END, iid=v.attrib.get('id', str(uuid.uuid4())),
                             values=(name, contact, purpose, host, date))

    def generate_pass(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error","Select a visitor first")
            return
        vid = selected[0]
        visitor = None
        for v in self.xmlm.get_all():
            if v.attrib.get('id') == vid:
                visitor = v
                break
        if not visitor:
            messagebox.showerror("Error","Visitor data not found")
            return
        qrfile = generate_qr(vid, "tempqr.png")
        pdffile = f"gatepass_{vid}.pdf"
        generate_pdf(visitor, qrfile, pdffile)
        messagebox.showinfo("Generated", f"Gate pass saved as {pdffile}")

    def delete_visitor(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error","Select a visitor first")
            return
        vid = selected[0]
        self.xmlm.delete(vid)
        self.refresh_list()
        messagebox.showinfo("Deleted","Visitor deleted")

# ---------------- Main ----------------
def main():
    root = tk.Tk()
    app = GatePassApp(root)
    root.mainloop()

if __name__=="__main__":
    main()
