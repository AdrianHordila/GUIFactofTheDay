import tkinter as tk
import webbrowser
from datetime import datetime
from queue import Empty, Queue
from threading import Event, Thread
from tkinter import ttk

from PIL import ImageTk

from aggregation import FeedAggregator
from console import DOMAINS
from images import load_thumbnails
from scheduler import FeedScheduler
from storage import INTERVALS, STATE_FILE, load_state, save_state, update_feed

ERROR_DURATION = 5000


def format_date(value):
    if not value:
        return "Unknown date"
    try:
        date = datetime.fromisoformat(value).astimezone()
        return date.strftime("%d %b %Y, %H:%M")
    except ValueError:
        return "Unknown date"


class ArticleCard(tk.Frame):

    def __init__(self, parent, article):
        super().__init__(parent, relief="groove", bd=1, padx=5, pady=5)
        self.photo = None
        self.url = article["url"]
        self.image_label = tk.Label(self)
        self.body = tk.Frame(self)
        self.body.pack(side="left", fill="both", expand=True)

        self.title = tk.Button(
            self.body, text=article["title"], command=self.open_article,
            anchor="w", justify="left",
        )
        self.title.pack(fill="x", anchor="w")
        date = format_date(article["published_at"])
        metadata = f"{article['source']} | {date}"
        self.meta = tk.Label(
            self.body, text=metadata,
            anchor="w", justify="left",
        )
        self.meta.pack(fill="x", pady=3)
        description = article["description"] or "No description available."
        self.description = tk.Label(
            self.body, text=description,
            anchor="w", justify="left",
        )
        self.description.pack(fill="x")
        self.body.bind("<Configure>", self.resize_text)

    def resize_text(self, event):
        width = max(100, event.width - 4)
        for widget in (self.title, self.meta, self.description):
            widget.configure(wraplength=width)

    def open_article(self):
        webbrowser.open(self.url)

    def set_image(self, image):
        self.photo = ImageTk.PhotoImage(image, master=self)
        self.image_label.configure(image=self.photo)
        self.image_label.pack(side="right", padx=5, anchor="n",
                              before=self.body)


class FeedViewer:

    def __init__(self, root, aggregator=None, state_path=STATE_FILE):
        self.root = root
        self.root.title("GUI Fact of The Day")
        self.root.geometry("760x550")
        self.root.minsize(500, 300)
        self.state_path = state_path
        self.state = load_state(state_path)
        self.domain = tk.StringVar(value=self.state["domain"])
        self.interval = tk.StringVar(value=str(self.state["interval"]))
        self.last_update = tk.StringVar(value="Last update: Never")
        self.error = tk.StringVar()
        self.error_id = None
        self.status = tk.StringVar(value="Loading articles...")
        self.results = Queue()
        self.images = Queue()
        self.cards = []
        self.generation = 0
        self.request_id = 0
        self.image_stop = Event()
        self.poll_id = None
        self.displayed_feed = None
        self.build_window()
        self.show_saved_feed()
        aggregator = FeedAggregator() if aggregator is None else aggregator
        self.scheduler = FeedScheduler(
            aggregator, self.domain.get(), self.queue_result,
            int(self.interval.get()) * 60,
        )
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.scheduler.start()
        self.poll_results()

    def build_window(self):
        controls = ttk.Frame(self.root, padding=5)
        controls.pack(fill="x")
        ttk.Label(controls, text="Domain:").pack(side="left")
        self.domain_box = ttk.Combobox(
            controls, textvariable=self.domain, values=DOMAINS,
            state="readonly", width=12,
        )
        self.domain_box.pack(side="left", padx=5)
        self.domain_box.bind("<<ComboboxSelected>>", self.change_domain)
        ttk.Label(controls, text="Interval (min):").pack(side="left")
        self.interval_box = ttk.Combobox(
            controls, textvariable=self.interval, values=INTERVALS,
            state="readonly", width=5,
        )
        self.interval_box.pack(side="left", padx=5)
        self.interval_box.bind("<<ComboboxSelected>>", self.change_interval)
        self.refresh_button = ttk.Button(
            controls, text="Refresh now", command=self.refresh,
        )
        self.refresh_button.pack(side="left", padx=5)

        feed = ttk.Frame(self.root, padding=5)
        feed.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(feed)
        scrollbar = ttk.Scrollbar(feed, orient="vertical",
                                  command=self.canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.card_list = tk.Frame(self.canvas)
        self.window_id = self.canvas.create_window(
            (0, 0), window=self.card_list, anchor="nw",
        )
        self.card_list.bind("<Configure>", self.update_scroll)
        self.canvas.bind("<Configure>", self.resize_list)
        self.root.bind("<MouseWheel>", self.scroll)
        self.root.bind("<Button-4>", self.scroll)
        self.root.bind("<Button-5>", self.scroll)
        ttk.Label(self.root, textvariable=self.error,
                  padding=5).pack(fill="x")
        ttk.Label(self.root, textvariable=self.last_update,
                  padding=5).pack(fill="x")
        ttk.Label(self.root, textvariable=self.status,
                  padding=5).pack(fill="x")

    def update_scroll(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def resize_list(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def scroll(self, event):
        if not str(event.widget).startswith(str(self.canvas)):
            return
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")

    def change_domain(self, event=None):
        self.clear_error()
        self.show_saved_feed()
        self.save_preferences()
        self.status.set("Loading articles...")
        self.request_id = self.scheduler.request_refresh(
            domain=self.domain.get(), force=False,
        )

    def change_interval(self, event=None):
        self.request_id = self.scheduler.request_refresh(
            interval=int(self.interval.get()) * 60, force=False,
        )
        self.status.set("Updating interval...")
        self.save_preferences()

    def refresh(self):
        self.status.set("Refreshing articles...")
        self.request_id = self.scheduler.request_refresh(force=True)

    def queue_result(self, result):
        self.results.put((self.scheduler.revision, result))

    def poll_results(self):
        try:
            while True:
                request_id, result = self.results.get_nowait()
                if request_id == self.request_id:
                    self.show_result(result)
        except Empty:
            pass
        try:
            while True:
                generation, index, image = self.images.get_nowait()
                if generation == self.generation and index < len(self.cards):
                    self.cards[index].set_image(image)
        except Empty:
            pass
        self.poll_id = self.root.after(100, self.poll_results)

    def clear_cards(self):
        self.image_stop.set()
        self.generation += 1
        for widget in self.card_list.winfo_children():
            widget.destroy()
        self.cards.clear()
        self.canvas.yview_moveto(0)

    def save_preferences(self):
        self.state["domain"] = self.domain.get()
        self.state["interval"] = int(self.interval.get())
        if not save_state(self.state, self.state_path):
            self.show_error("Could not save preferences.")

    def clear_error(self):
        if self.error_id is not None:
            self.root.after_cancel(self.error_id)
            self.error_id = None
        self.error.set("")

    def show_error(self, message):
        self.clear_error()
        self.error.set(message)
        self.error_id = self.root.after(ERROR_DURATION, self.clear_error)

    def show_saved_feed(self):
        domain = self.domain.get()
        feed = self.state["feeds"].get(domain)
        if feed:
            date = datetime.fromisoformat(feed["updated_at"]).astimezone()
            time_text = date.strftime("%d %b %Y, %H:%M:%S")
            self.last_update.set(f"Last update: {time_text}")
        else:
            self.last_update.set("Last update: Never")
        articles = feed["articles"] if feed else []
        if self.displayed_feed != (domain, articles):
            self.render_articles(articles)
            self.displayed_feed = (domain, articles)

    def show_result(self, result):
        if result["domain"] != self.domain.get():
            return
        self.clear_error()
        changed = update_feed(self.state, result)
        saved = self.state["feeds"].get(self.domain.get())
        self.show_saved_feed()
        if changed and not save_state(self.state, self.state_path):
            self.show_error("Could not save articles.")
        if result["errors"]:
            names = ", ".join(result["errors"])
            self.show_error(f"Could not fetch: {names}")
        elif not result["articles"]:
            self.show_error("No new articles received.")
        mode = "cache" if result["from_cache"] else "network"
        if not result["articles"] and saved:
            mode = "saved"
        self.status.set(f"{len(self.cards)} articles | {mode}")

    def render_articles(self, articles):
        self.clear_cards()
        for article in articles:
            card = ArticleCard(self.card_list, article)
            card.pack(fill="x", pady=3)
            self.cards.append(card)
        if not articles:
            ttk.Label(self.card_list, text="No articles available.").pack(
                pady=5,
            )
            return
        self.image_stop = Event()
        Thread(
            target=load_thumbnails,
            args=(articles, self.images, self.generation, self.image_stop),
            daemon=True,
        ).start()

    def close(self):
        self.scheduler.stop()
        self.clear_error()
        self.image_stop.set()
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
        self.root.destroy()
