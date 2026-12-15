
import threading
import customtkinter as ctk

from vega_events import events


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VegaApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("VEGA | Personal AI Assistant")
        self.geometry("1000x650")
        self.minsize(800, 550)

        self.configure(fg_color="#10121A")

        self.listener_thread = None
        self.listener_started = False

        self.create_interface()

        # Start hidden; wake word will show the window.
        self.withdraw()

        self.start_listener()

        self.after(200, self.check_events)

        self.protocol("WM_DELETE_WINDOW", self.hide_window)

    def create_interface(self):

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        sidebar = ctk.CTkFrame(
            self,
            width=230,
            corner_radius=0,
            fg_color="#171A26"
        )

        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="VEGA",
            font=("Segoe UI", 32, "bold"),
            text_color="#8291FF"
        ).pack(pady=(45, 5))

        ctk.CTkLabel(
            sidebar,
            text="PERSONAL AI ASSISTANT",
            font=("Segoe UI", 10),
            text_color="#85899B"
        ).pack(pady=(0, 45))

        self.status_label = ctk.CTkLabel(
            sidebar,
            text="● STARTING",
            font=("Segoe UI", 13, "bold"),
            text_color="#F0B45B"
        )

        self.status_label.pack(pady=15)

        ctk.CTkButton(
            sidebar,
            text="Hide VEGA",
            command=self.hide_window
        ).pack(side="bottom", padx=20, pady=30, fill="x")

        # Main panel
        main = ctk.CTkFrame(
            self,
            fg_color="#10121A",
            corner_radius=0
        )

        main.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=35,
            pady=30
        )

        ctk.CTkLabel(
            main,
            text="Your AI Assistant",
            font=("Segoe UI", 26, "bold"),
            text_color="white"
        ).pack(anchor="w", pady=(10, 35))

        self.heading = ctk.CTkLabel(
            main,
            text="VEGA is starting...",
            font=("Segoe UI", 25, "bold"),
            text_color="#8291FF"
        )

        self.heading.pack(pady=(100, 15))

        self.description = ctk.CTkLabel(
            main,
            text="Please wait while the voice system initializes.",
            font=("Segoe UI", 14),
            text_color="#A0A5B5"
        )

        self.description.pack()

        self.wake_indicator = ctk.CTkLabel(
            main,
            text="MICROPHONE: INITIALIZING",
            font=("Segoe UI", 12, "bold"),
            text_color="#F0B45B"
        )

        self.wake_indicator.pack(pady=45)

    def start_listener(self):

        def run_listener():

            try:
                import listener

                listener.main()

            except Exception as error:

                print(f"VEGA listener error: {error}")

                self.after(
                    0,
                    lambda: self.set_error(str(error))
                )

            else:

                self.after(
                    0,
                    self.set_offline
                )

        self.listener_thread = threading.Thread(
            target=run_listener,
            daemon=True
        )

        self.listener_thread.start()
        self.listener_started = True

    def check_events(self):

        try:

            while True:

                event = events.get_nowait()

                if event == "wake_detected":
                    self.show_window()

        except Exception:
            pass

        if self.listener_thread and self.listener_thread.is_alive():

            self.status_label.configure(
                text="● VEGA ONLINE",
                text_color="#55D69E"
            )

            if self.heading.cget("text") == "VEGA is starting...":

                self.heading.configure(
                    text="VEGA is sleeping"
                )

                self.description.configure(
                    text="Say 'Hey VEGA' whenever you need me."
                )

                self.wake_indicator.configure(
                    text="MICROPHONE: ACTIVE",
                    text_color="#55D69E"
                )

        self.after(200, self.check_events)

    def show_window(self):

        self.deiconify()
        self.lift()
        self.focus_force()

        self.heading.configure(
            text="I'm listening!",
            text_color="#55D69E"
        )

        self.description.configure(
            text="VEGA has detected your wake word."
        )

        self.wake_indicator.configure(
            text="MICROPHONE: LISTENING",
            text_color="#55D69E"
        )

    def hide_window(self):

        self.withdraw()

    def set_error(self, error):

        self.status_label.configure(
            text="● ERROR",
            text_color="#FF6666"
        )

        self.heading.configure(
            text="VEGA encountered an error",
            text_color="#FF6666"
        )

        self.description.configure(
            text=error
        )

    def set_offline(self):

        self.status_label.configure(
            text="● VEGA OFFLINE",
            text_color="#FF6666"
        )

        self.heading.configure(
            text="VEGA is offline"
        )

        self.description.configure(
            text="Restart VEGA to use the assistant again."
        )


if __name__ == "__main__":

    app = VegaApp()
    app.mainloop()
