import tkinter as tk
from tkinter import ttk, messagebox
import database

database.create_tables()

root = tk.Tk()
root.title("FoodCycle - Surplus Food Sharing Platform")
root.geometry("750x500")

# ---------- Form ----------
form = tk.LabelFrame(root, text="Add Surplus Food", padx=10, pady=10)
form.pack(fill="x", padx=10, pady=10)

tk.Label(form, text="Donor ID").grid(row=0, column=0, sticky="w", pady=3)
tk.Label(form, text="Food Name").grid(row=1, column=0, sticky="w", pady=3)
tk.Label(form, text="Quantity").grid(row=0, column=2, sticky="w", padx=(20, 0), pady=3)
tk.Label(form, text="Expiry (YYYY-MM-DD HH:MM)").grid(row=1, column=2, sticky="w", padx=(20, 0), pady=3)

donor_entry = tk.Entry(form, width=25)
food_entry = tk.Entry(form, width=25)
qty_entry = tk.Entry(form, width=25)
expiry_entry = tk.Entry(form, width=25)

donor_entry.grid(row=0, column=1, pady=3)
food_entry.grid(row=1, column=1, pady=3)
qty_entry.grid(row=0, column=3, pady=3)
expiry_entry.grid(row=1, column=3, pady=3)

# ---------- Table ----------
columns = ("id", "food", "qty", "location", "expiry", "status")
table = ttk.Treeview(root, columns=columns, show="headings", height=12)
for col, text, width in [
    ("id", "ID", 50),
    ("food", "Food", 160),
    ("qty", "Quantity", 90),
    ("location", "Location", 150),
    ("expiry", "Expiry", 130),
    ("status", "Status", 90),
]:
    table.heading(col, text=text)
    table.column(col, width=width)
table.pack(fill="both", expand=True, padx=10, pady=5)

# ---------- Functions ----------
def load_data():
    for row in table.get_children():
        table.delete(row)
    for row in database.get_all_food():
        table.insert("", "end", values=row)

def clear_fields():
    for entry in (donor_entry, food_entry, qty_entry, expiry_entry):
        entry.delete(0, tk.END)

def add_item():
    donor = donor_entry.get().strip()
    food = food_entry.get().strip()
    qty = qty_entry.get().strip()
    expiry = expiry_entry.get().strip()

    if not donor or not food or not qty or not expiry:
        messagebox.showwarning("Missing Data", "Please fill in all fields.")
        return
    if not donor.isdigit():
        messagebox.showerror("Invalid Input", "Donor ID must be a number.")
        return

    database.add_food(int(donor), food, qty, "Default Location", expiry)
    clear_fields()
    load_data()
    messagebox.showinfo("Success", "Food item added.")

def delete_item():
    selected = table.focus()
    if not selected:
        messagebox.showwarning("No Selection", "Select a row to delete.")
        return
    food_id = table.item(selected)["values"][0]
    if messagebox.askyesno("Confirm", "Delete this item?"):
        database.delete_food(food_id)
        load_data()

# ---------- Buttons ----------
btn_frame = tk.Frame(root)
btn_frame.pack(pady=10)

tk.Button(btn_frame, text="Add Food", width=15, command=add_item).grid(row=0, column=0, padx=5)
tk.Button(btn_frame, text="Delete Selected", width=15, command=load_data and delete_item).grid(row=0, column=1, padx=5)
tk.Button(btn_frame, text="Clear Fields", width=15, command=clear_fields).grid(row=0, column=2, padx=5)

load_data()
root.mainloop()