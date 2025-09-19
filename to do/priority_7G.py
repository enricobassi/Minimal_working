# ==============================================================================
# Priority Board - App Desktop Locale per la Gestione di Progetti (v2.1)
# ==============================================================================
# Creato da Gemini (Google AI)
#
# Changelog v2.1:
#   - Layout bilanciato: i pannelli sinistro e destro ora hanno la stessa dimensione.
#
# Dipendenze:
#   pip install customtkinter pytz
# ==============================================================================

import customtkinter as ctk
import json
import os
import uuid
import time
from datetime import datetime, timedelta, date
import pytz
from tkinter import filedialog, messagebox, simpledialog

# --- CONFIGURAZIONE GLOBALE ---
APP_NAME = "Priority Board"
DEFAULT_FILENAME = "priorityboard.json"
TIMEZONE = pytz.timezone("Europe/Rome")

# --- CLASSE PER LA GESTIONE DEI DATI ---

class DataManager:
    """Gestisce la logica di caricamento, salvataggio e manipolazione dei dati."""

    def __init__(self, filepath):
        self.filepath = filepath
        self.data = self._load_or_initialize()

    def _load_or_initialize(self):
        """Carica i dati dal file JSON o crea una struttura dati vuota."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                return self._normalize_data(data)
            except (json.JSONDecodeError, KeyError):
                os.rename(self.filepath, f"{self.filepath}.bak_{int(time.time())}")
                return self._get_default_data()
        else:
            return self._get_default_data()

    def _get_default_data(self):
        return {"projects": [], "order": []}

    def _normalize_data(self, data):
        if not isinstance(data, dict): return self._get_default_data()
        
        normalized = {
            "projects": data.get("projects", []),
            "order": data.get("order", [])
        }
        project_ids = {p.get("id") for p in normalized["projects"]}
        valid_order = []
        seen_ids = set()
        for pid in normalized["order"]:
            if pid in project_ids and pid not in seen_ids:
                valid_order.append(pid)
                seen_ids.add(pid)
        normalized["order"] = valid_order
        return normalized

    def save_data(self):
        with open(self.filepath, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2)

    def change_filepath(self, new_filepath):
        self.filepath = new_filepath
        self.data = self._load_or_initialize()
        self.save_data()

    def import_data(self, import_filepath):
        try:
            with open(import_filepath, 'r', encoding='utf-8') as f:
                import_data = json.load(f)
            
            import_data = self._normalize_data(import_data)
            existing_ids = {p["id"] for p in self.data["projects"]}
            existing_names = {p["name"].lower() for p in self.data["projects"]}

            for project in import_data.get("projects", []):
                if project.get("id") in existing_ids:
                    project["id"] = f"p_{uuid.uuid4().hex[:8]}"
                if project.get("name", "").lower() in existing_names:
                    project["name"] = f"{project['name']} (import)"
                project["status"] = project.get("status", "open")
                self.data["projects"].append(project)
                if project["status"] == "open":
                    self.data["order"].append(project["id"])
            return True
        except Exception:
            return False

    def get_project_by_id(self, project_id):
        for p in self.data["projects"]:
            if p["id"] == project_id:
                return p
        return None
    
    def get_display_projects(self, search_query=""):
        projects_map = {p["id"]: p for p in self.data["projects"] if p.get("status", "open") == "open"}
        self.data["order"] = [pid for pid in self.data["order"] if pid in projects_map]
        display_list = []
        for project_id in self.data["order"]:
            project = projects_map.get(project_id)
            if project and search_query.lower() in project.get("name", "").lower():
                display_list.append(self._enrich_project_for_display(project))
        return display_list
    
    def get_archived_projects(self):
        return [self._enrich_project_for_display(p) for p in self.data["projects"] if p.get("status") == "archived"]

    def _enrich_project_for_display(self, project):
        now_ts = int(time.time() * 1000)
        updated_at = project.get("updatedAt", now_ts)
        
        if project.get("status") == "archived":
            state_text, state_color = "Archiviato", "gray"
        elif project.get("active"):
            state_text, state_color = "Attivo", "green"
        elif (now_ts - updated_at) / (1000 * 3600 * 24) >= 7:
            state_text, state_color = "In attesa", "gray"
        else:
            state_text, state_color = "Intermedio", "orange"
        
        next_due, due_highlight = self._calculate_next_due(project.get("tasks", []))
        
        enriched = project.copy()
        enriched.update({
            "display_state_text": state_text,
            "display_state_color": state_color,
            "display_updated_at": self.format_timestamp(updated_at, "gg/mm/aa"),
            "display_next_due_ts": next_due,
            "display_next_due": self.format_timestamp(next_due, "gg/mm/aa") if next_due else "Nessuna",
            "display_due_highlight": due_highlight
        })
        return enriched

    def _calculate_next_due(self, tasks):
        if not tasks: return None, None
        
        now = datetime.now(TIMEZONE)
        today_start = TIMEZONE.localize(datetime(now.year, now.month, now.day))
        
        future_tasks = sorted([t for t in tasks if t.get("due") and t["due"] >= today_start.timestamp() * 1000], key=lambda t: t["due"])
        past_tasks = sorted([t for t in tasks if t.get("due") and t["due"] < today_start.timestamp() * 1000], key=lambda t: t["due"], reverse=True)
        
        next_task_due_ts = None
        if past_tasks: next_task_due_ts = past_tasks[0]["due"]
        elif future_tasks: next_task_due_ts = future_tasks[0]["due"]
        
        if not next_task_due_ts: return None, None

        due_date = datetime.fromtimestamp(next_task_due_ts / 1000, tz=TIMEZONE)
        days_diff = (due_date.date() - today_start.date()).days
        
        highlight = "standard"
        if days_diff < 0: highlight = "overdue"
        elif days_diff == 0: highlight = "today"
        elif days_diff <= 3: highlight = "soon"

        return next_task_due_ts, highlight

    def format_timestamp(self, ts_ms, fmt="gg/mm/aa HH:MM"):
        if not ts_ms: return ""
        dt_obj = datetime.fromtimestamp(ts_ms / 1000, tz=TIMEZONE)
        if fmt == "gg/mm/aa": return dt_obj.strftime("%d/%m/%y")
        return dt_obj.strftime("%d/%m/%y %H:%M")

    def add_project(self, name):
        now = int(time.time() * 1000)
        new_project = {
            "id": f"p_{uuid.uuid4().hex[:8]}", "name": name, "createdAt": now, "updatedAt": now,
            "active": False, "status": "open", "tasks": []
        }
        self.data["projects"].append(new_project)
        self.data["order"].insert(0, new_project["id"])
        return new_project["id"]

    def update_project(self, project_id, **kwargs):
        project = self.get_project_by_id(project_id)
        if project:
            project.update(kwargs)
            project["updatedAt"] = int(time.time() * 1000)
            return True
        return False

    def set_project_active(self, project_id):
        project = self.get_project_by_id(project_id)
        if project:
            for p in self.data["projects"]: p["active"] = False
            project["active"] = True
            project["updatedAt"] = int(time.time() * 1000)
            if project_id in self.data["order"]: self.data["order"].remove(project_id)
            self.data["order"].insert(0, project_id)
            return True
        return False

    def add_task(self, project_id, text, due_date_str=None):
        project = self.get_project_by_id(project_id)
        if project:
            now = int(time.time() * 1000)
            due_ts = None
            if due_date_str:
                try:
                    dt = datetime.strptime(due_date_str, "%d/%m/%y")
                    dt_aware = TIMEZONE.localize(dt.replace(hour=23, minute=59, second=59))
                    due_ts = int(dt_aware.timestamp() * 1000)
                except ValueError: pass
            new_task = {"id": f"t_{uuid.uuid4().hex[:8]}", "text": text, "createdAt": now, "due": due_ts}
            project["tasks"].append(new_task)
            project["updatedAt"] = now
            return True
        return False

    def complete_task(self, project_id, task_id):
        project = self.get_project_by_id(project_id)
        if project:
            initial_len = len(project["tasks"])
            project["tasks"] = [t for t in project["tasks"] if t["id"] != task_id]
            if len(project["tasks"]) < initial_len:
                project["updatedAt"] = int(time.time() * 1000)
                return True
        return False

    def move_project_in_order(self, project_id, direction):
        try:
            idx = self.data["order"].index(project_id)
            if direction == 'up' and idx > 0:
                self.data["order"][idx], self.data["order"][idx - 1] = self.data["order"][idx - 1], self.data["order"][idx]
            elif direction == 'down' and idx < len(self.data["order"]) - 1:
                self.data["order"][idx], self.data["order"][idx + 1] = self.data["order"][idx + 1], self.data["order"][idx]
        except ValueError:
            pass

    def sort_projects_by_due_date(self):
        enriched_projects = [self._enrich_project_for_display(p) for p in self.data["projects"] if p.get("status") == "open"]
        enriched_projects.sort(key=lambda p: (
            p["display_next_due_ts"] is None, 
            p["display_next_due_ts"],
            not p.get("active", False),
            -p.get("updatedAt", 0)
        ))
        self.data["order"] = [p["id"] for p in enriched_projects]

    def get_all_open_tasks(self):
        all_tasks = []
        open_projects = [p for p in self.data["projects"] if p.get("status") == "open"]
        for project in open_projects:
            for task in project.get("tasks", []):
                task_copy = task.copy()
                task_copy["project_id"] = project["id"]
                task_copy["project_name"] = project["name"]
                all_tasks.append(task_copy)
        all_tasks.sort(key=lambda t: (t.get("due") is None, t.get("due"), t.get("createdAt")))
        return all_tasks

# --- CLASSE PRINCIPALE DELL'APPLICAZIONE (UI) ---

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1000x700")
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")
        
        self.data_manager = DataManager(DEFAULT_FILENAME)
        self.current_project_id = None
        self._debounce_save_job = None
        self._reminder_shown_today = False

        self.grid_rowconfigure(1, weight=1)
        # --- MODIFICA 1: Assegna lo stesso peso a entrambe le colonne ---
        self.grid_columnconfigure((0, 1), weight=1) 
        
        self._create_toolbar()
        self._create_main_view()
        
        self.bind("<KeyPress-Up>", self._handle_key_move)
        self.bind("<KeyPress-Down>", self._handle_key_move)
        
        self.refresh_main_views()
        self.show_project_details(None)
        self._schedule_daily_reminder()

    def _create_toolbar(self):
        toolbar = ctk.CTkFrame(self, height=40, corner_radius=0)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=5, pady=5)
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.refresh_main_views())
        search_entry = ctk.CTkEntry(toolbar, placeholder_text="Cerca progetto...", textvariable=self.search_var)
        search_entry.pack(side="left", padx=(10, 5), pady=5, fill="x", expand=True)
        ctk.CTkButton(toolbar, text="+ Aggiungi Progetto", width=120, command=self._add_project).pack(side="left", padx=5, pady=5)
        ctk.CTkButton(toolbar, text="Salva", width=70, command=self._save_now).pack(side="left", padx=5, pady=5)
        menu = ctk.CTkOptionMenu(toolbar, values=["File...", "Collega JSON...", "Apri JSON...", "Importa (merge)..."],
                                 command=self._handle_file_menu, width=80)
        menu.pack(side="left", padx=(5,10), pady=5)
        menu.set("File...")

    def _create_main_view(self):
        # --- MODIFICA 2: Rimuovi la larghezza fissa (width=300) ---
        self.project_list_frame = ctk.CTkScrollableFrame(self, corner_radius=0)
        self.project_list_frame.grid(row=1, column=0, sticky="nsew", padx=(5,0), pady=5)
        
        self.detail_frame = ctk.CTkFrame(self)
        self.detail_frame.grid(row=1, column=1, sticky="nsew", padx=5, pady=5)

        self.tab_view = ctk.CTkTabview(self.project_list_frame)
        self.tab_view.pack(expand=True, fill="both")
        self.tab_view.add("Aperti")
        self.tab_view.add("Archivio")
        self.tab_view.add("Tutti i Task")
        self.tab_view.tab("Aperti").grid_columnconfigure(0, weight=1)
        self.tab_view.tab("Archivio").grid_columnconfigure(0, weight=1)
        self.tab_view.tab("Tutti i Task").grid_columnconfigure(0, weight=1)
        
    def _handle_file_menu(self, choice):
        if choice == "Collega JSON...":
            filepath = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")], initialfile="priorityboard.json", title="Collega a un nuovo file JSON")
            if filepath:
                self.data_manager.change_filepath(filepath)
                self.refresh_all()
                messagebox.showinfo("Successo", f"Dati ora collegati a:\n{filepath}")
        elif choice == "Apri JSON...":
            if messagebox.askokcancel("Apri JSON", "L'operazione sostituirà lo stato attuale. Continuare?"):
                filepath = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")], title="Apri file JSON")
                if filepath:
                    self.data_manager.change_filepath(filepath)
                    self.refresh_all()
        elif choice == "Importa (merge)...":
            filepath = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")], title="Importa dati da un file JSON")
            if filepath:
                if self.data_manager.import_data(filepath):
                    self.refresh_all()
                    self._schedule_save()
                    messagebox.showinfo("Successo", "Dati importati con successo.")
                else:
                    messagebox.showerror("Errore", "Impossibile importare i dati dal file selezionato.")
        self.after(100, lambda: self.winfo_children()[0].winfo_children()[-1].set("File..."))

    def refresh_main_views(self):
        for tab_name in ["Aperti", "Archivio", "Tutti i Task"]:
            for widget in self.tab_view.tab(tab_name).winfo_children():
                widget.destroy()
        open_projects = self.data_manager.get_display_projects(self.search_var.get())
        for project in open_projects:
            self._create_project_list_item(self.tab_view.tab("Aperti"), project)
        archived_projects = self.data_manager.get_archived_projects()
        for project in archived_projects:
            self._create_project_list_item(self.tab_view.tab("Archivio"), project)
        self._populate_all_tasks_view()


    def _create_project_list_item(self, parent, project):
        item_frame = ctk.CTkFrame(parent, fg_color=("gray85", "gray20") if self.current_project_id == project["id"] else "transparent")
        item_frame.pack(fill="x", pady=(0, 2), padx=2)
        item_frame.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
        status_indicator = ctk.CTkLabel(item_frame, text="●", text_color=project["display_state_color"], width=10)
        status_indicator.pack(side="left", padx=(5, 2))
        status_indicator.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
        info_frame = ctk.CTkFrame(item_frame, fg_color="transparent")
        info_frame.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        info_frame.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
        name_label = ctk.CTkLabel(info_frame, text=project["name"], anchor="w", font=ctk.CTkFont(weight="bold"))
        name_label.pack(fill="x")
        name_label.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
        due_text = f"Scad: {project['display_next_due']}"
        highlight_map = {"overdue": ("red", "! "), "today": ("orange", "• "), "soon": ("orange", "")}
        highlight_color, prefix = highlight_map.get(project.get("display_due_highlight"), ("gray", ""))
        
        sub_info_text = f"{project['display_state_text']} · Agg: {project['display_updated_at']}"
        
        sub_info = ctk.CTkLabel(info_frame, text=sub_info_text, anchor="w", text_color="gray", font=ctk.CTkFont(size=11))
        sub_info.pack(fill="x")
        sub_info.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
        due_info = ctk.CTkLabel(info_frame, text=prefix + due_text, anchor="w", text_color=highlight_color, font=ctk.CTkFont(size=11))
        due_info.pack(fill="x")
        due_info.bind("<Button-1>", lambda e, pid=project["id"]: self.show_project_details(pid))
        
    def _populate_all_tasks_view(self):
        all_tasks_tab = self.tab_view.tab("Tutti i Task")
        all_tasks = self.data_manager.get_all_open_tasks()

        if not all_tasks:
            ctk.CTkLabel(all_tasks_tab, text="Nessun task attivo.", text_color="gray").pack(pady=10)
            return
        
        for task in all_tasks:
            task_frame = ctk.CTkFrame(all_tasks_tab, fg_color="transparent")
            task_frame.pack(fill="x", pady=2, padx=2)

            check_var = ctk.IntVar()
            checkbox = ctk.CTkCheckBox(task_frame, text=task["text"], variable=check_var, 
                                       command=lambda pid=task["project_id"], tid=task["id"]: self._complete_task(pid, tid))
            checkbox.pack(side="left", fill="x", expand=True)
            
            project_tag = ctk.CTkButton(task_frame, text=task["project_name"], height=20, font=ctk.CTkFont(size=10),
                                        fg_color="gray", text_color="white",
                                        command=lambda pid=task["project_id"]: self._go_to_project(pid))
            project_tag.pack(side="right", padx=(5,0))

            due_text = self.data_manager.format_timestamp(task.get('due'), 'gg/mm/aa') or 'Nessuna'
            _, highlight = self.data_manager._calculate_next_due([task])
            highlight_map = {"overdue": "red", "today": "orange", "soon": "orange"}
            color = highlight_map.get(highlight, "gray")
            
            due_label = ctk.CTkLabel(task_frame, text=f"scad: {due_text}", text_color=color, font=ctk.CTkFont(size=11))
            due_label.pack(side="right", padx=5)

    def show_project_details(self, project_id):
        self.current_project_id = project_id
        for widget in self.detail_frame.winfo_children(): widget.destroy()

        if not project_id:
            ctk.CTkLabel(self.detail_frame, text="Seleziona un progetto", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=20)
            self.refresh_main_views()
            return
            
        project = self.data_manager.get_project_by_id(project_id)
        if not project: return

        header_frame = ctk.CTkFrame(self.detail_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=10, pady=(10, 5))
        name_var = ctk.StringVar(value=project["name"])
        name_entry = ctk.CTkEntry(header_frame, textvariable=name_var, font=ctk.CTkFont(size=20, weight="bold"))
        name_entry.pack(side="left", fill="x", expand=True)
        name_var.trace_add("write", lambda *args, pid=project_id, var=name_var: self._update_project_name(pid, var.get()))
        
        actions_frame = ctk.CTkFrame(self.detail_frame, fg_color="transparent")
        actions_frame.pack(fill="x", padx=10, pady=5)
        
        if project.get("status") == "open":
            if not project.get("active"):
                ctk.CTkButton(actions_frame, text="Segna come Attivo", command=lambda: self._set_active(project_id)).pack(side="left", padx=5)
            else:
                 ctk.CTkButton(actions_frame, text="Segna come Intermedio", command=lambda: self._set_inactive(project_id)).pack(side="left", padx=5)
            ctk.CTkButton(actions_frame, text="Archivia", command=lambda: self._archive_project(project_id)).pack(side="left", padx=5)
            ctk.CTkButton(actions_frame, text="Elimina", fg_color="red", hover_color="darkred", command=lambda: self._delete_project(project_id)).pack(side="right", padx=5)
        else:
            ctk.CTkButton(actions_frame, text="Ripristina", command=lambda: self._restore_project(project_id)).pack(side="left", padx=5)
            ctk.CTkButton(actions_frame, text="Elimina", fg_color="red", hover_color="darkred", command=lambda: self._delete_project(project_id)).pack(side="right", padx=5)
        
        if project.get("status") == "open": self._create_add_task_section(project_id)
        self._create_task_list(project_id)
        self.refresh_main_views()

    def _create_add_task_section(self, project_id):
        add_task_frame = ctk.CTkFrame(self.detail_frame)
        add_task_frame.pack(fill="x", padx=10, pady=10)
        task_text_var = ctk.StringVar()
        task_entry = ctk.CTkEntry(add_task_frame, placeholder_text="Nuovo task...", textvariable=task_text_var)
        task_entry.pack(fill="x", padx=5, pady=5)
        due_date_frame = ctk.CTkFrame(add_task_frame, fg_color="transparent")
        due_date_frame.pack(fill="x", padx=5, pady=(0, 5))
        due_date_var = ctk.StringVar()
        due_date_entry = ctk.CTkEntry(due_date_frame, placeholder_text="Scadenza (gg/mm/aa)", textvariable=due_date_var, width=150)
        due_date_entry.pack(side="left")
        weekdays = self._get_next_weekdays(5)
        labels = ["L", "M", "W", "G", "V"]
        for i, (day_str, day_obj) in enumerate(weekdays):
            btn = ctk.CTkButton(due_date_frame, text=labels[day_obj.weekday()], width=30, command=lambda d=day_str: due_date_var.set(d))
            btn.pack(side="left", padx=(5,0))
        add_btn = ctk.CTkButton(add_task_frame, text="Aggiungi Task", command=lambda: self._add_task(project_id, task_text_var, due_date_var))
        add_btn.pack(pady=(0, 5))
        task_entry.bind("<Return>", lambda e: add_btn.invoke())

    def _get_next_weekdays(self, count):
        weekdays = []
        current_date = date.today()
        while len(weekdays) < count:
            if current_date.weekday() < 5:
                weekdays.append((current_date.strftime("%d/%m/%y"), current_date))
            current_date += timedelta(days=1)
        return weekdays

    def _create_task_list(self, project_id):
        project = self.data_manager.get_project_by_id(project_id)
        if not project: return
        tasks_header = ctk.CTkLabel(self.detail_frame, text="Tasks", font=ctk.CTkFont(size=16, weight="bold"))
        tasks_header.pack(fill="x", padx=10, pady=(10, 0))
        tasks_container = ctk.CTkScrollableFrame(self.detail_frame)
        tasks_container.pack(fill="both", expand=True, padx=10, pady=5)
        tasks = project.get("tasks", [])
        tasks.sort(key=lambda t: (t.get("due") is None, t.get("due"), t.get("createdAt")))
        if not tasks:
            ctk.CTkLabel(tasks_container, text="Nessun task in questo progetto.", text_color="gray").pack(pady=10)
            return
        for task in tasks:
            task_frame = ctk.CTkFrame(tasks_container, fg_color="transparent")
            task_frame.pack(fill="x", pady=2)
            check_var = ctk.IntVar()
            checkbox = ctk.CTkCheckBox(task_frame, text=task["text"], variable=check_var, command=lambda pid=project_id, tid=task["id"]: self._complete_task(pid, tid))
            checkbox.pack(side="left", fill="x", expand=True)
            meta_text = f"scad: {self.data_manager.format_timestamp(task.get('due'), 'gg/mm/aa') or '–'} · agg: {self.data_manager.format_timestamp(task.get('createdAt'), 'gg/mm/aa')}"
            meta_label = ctk.CTkLabel(task_frame, text=meta_text, text_color="gray", font=ctk.CTkFont(size=10))
            meta_label.pack(side="right")

    def _schedule_save(self):
        if self._debounce_save_job: self.after_cancel(self._debounce_save_job)
        self._debounce_save_job = self.after(1000, self._save_now)
    
    def _save_now(self): self.data_manager.save_data()

    def refresh_all(self):
        self.refresh_main_views()
        self.show_project_details(self.current_project_id)
        
    def _schedule_daily_reminder(self):
        now = datetime.now(TIMEZONE)
        if now.hour == 9 and not self._reminder_shown_today:
            self._show_reminder_popup()
            self._reminder_shown_today = True
        elif now.hour != 9:
            self._reminder_shown_today = False
        self.after(60000, self._schedule_daily_reminder)

    def _show_reminder_popup(self):
        projects = self.data_manager.get_display_projects()
        message = "È ora di rivedere le tue priorità!\n\n"
        for p in projects[:10]:
            message += f"• {p['name']} (Prox scad: {p['display_next_due']})\n"
        messagebox.showinfo("Promemoria Priorità", message)

    def _handle_key_move(self, event):
        if not self.current_project_id: return
        direction = None
        if event.keysym == "Up": direction = "up"
        elif event.keysym == "Down": direction = "down"
        if direction:
            self.data_manager.move_project_in_order(self.current_project_id, direction)
            self._schedule_save()
            self.refresh_main_views()

    def _go_to_project(self, project_id):
        self.tab_view.set("Aperti")
        self.show_project_details(project_id)

    def _add_project(self):
        dialog = ctk.CTkInputDialog(text="Inserisci il nome del nuovo progetto:", title="Aggiungi Progetto")
        name = dialog.get_input()
        if name:
            new_id = self.data_manager.add_project(name)
            self._schedule_save()
            self.refresh_all()
            self.show_project_details(new_id)

    def _update_project_name(self, project_id, new_name):
        self.data_manager.update_project(project_id, name=new_name)
        self._schedule_save()
        self.refresh_main_views()

    def _set_active(self, project_id):
        self.data_manager.set_project_active(project_id)
        self._schedule_save()
        self.refresh_all()
        
    def _set_inactive(self, project_id):
        self.data_manager.update_project(project_id, active=False)
        self._schedule_save()
        self.refresh_all()

    def _archive_project(self, project_id):
        self.data_manager.update_project(project_id, status="archived", active=False)
        self._schedule_save()
        self.current_project_id = None
        self.refresh_all()
    
    def _restore_project(self, project_id):
        self.data_manager.update_project(project_id, status="open")
        self.data_manager.data["order"].append(project_id)
        self._schedule_save()
        self.refresh_all()

    def _delete_project(self, project_id):
        if messagebox.askyesno("Conferma Eliminazione", "Sei sicuro di voler eliminare questo progetto?"):
            self.data_manager.data["projects"] = [p for p in self.data_manager.data["projects"] if p["id"] != project_id]
            self.data_manager.data["order"] = [pid for pid in self.data_manager.data["order"] if pid != project_id]
            self._schedule_save()
            self.current_project_id = None
            self.refresh_all()

    def _add_task(self, project_id, text_var, due_var):
        text = text_var.get()
        if text:
            self.data_manager.add_task(project_id, text, due_var.get())
            self.data_manager.sort_projects_by_due_date()
            self._schedule_save()
            text_var.set("")
            due_var.set("")
            self.refresh_all()

    def _complete_task(self, project_id, task_id):
        self.after(100, lambda: self._process_task_completion(project_id, task_id))

    def _process_task_completion(self, project_id, task_id):
        self.data_manager.complete_task(project_id, task_id)
        self.data_manager.sort_projects_by_due_date()
        self._schedule_save()
        self.refresh_all()

if __name__ == "__main__":
    app = App()
    app.mainloop()