"""Optional Pi desktop companion. The desktop Wi-Fi menu owns network selection."""
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

BROWSER = "/usr/bin/netsurf-gtk"
LANDING = "http://neverssl.com/"


def read_nm(*args):
    result = subprocess.run(
        ["/usr/bin/nmcli", "--colors", "no", *args], check=True,
        env={**os.environ, "LC_ALL": "C"}, timeout=12,
        capture_output=True, text=True,
    )
    return result.stdout.strip()


def connectivity(read=read_nm, probe=None):
    try:
        devices = read("-t", "-f", "TYPE,STATE", "device", "status")
        if "wifi:connected" not in devices.splitlines():
            return "disconnected"
        result = read("networking", "connectivity", "check")
        if probe is not None and result != "portal":
            return "full" if probe() else "limited"
        return result if result in ("full", "portal", "limited") else "unknown"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "unknown"


def browser():
    return subprocess.Popen([BROWSER, LANDING], start_new_session=True)


def window(root, check=connectivity, launch=browser):
    import tkinter as tk
    root.title("CloudStick Wi-Fi")
    root.configure(bg="white")
    tk.Label(root, text="CloudStick     /     Wi-Fi", bg="#093640", fg="white",
             font=("Sans", 13, "bold"), anchor="w", pady=12, padx=22).pack(fill="x")
    frame = tk.Frame(root, bg="white", padx=22, pady=16)
    frame.pack(fill="both", expand=True)
    tk.Label(frame, text="Connect to a network", font=("Sans", 16, "bold"),
             fg="#093640", bg="white").pack(anchor="w")
    tk.Label(frame, text="Choose a network from the Wi-Fi icon at the top of the desktop, "
             "then check the connection here.", justify="left", fg="#234760",
             bg="white", wraplength=390).pack(anchor="w", pady=10)
    message = tk.StringVar(value="On GuestNet, use Guest Wi-Fi sign-in to accept the terms. "
                                 "Your CloudStick accounts stay set up.")
    tk.Label(frame, textvariable=message, wraplength=370, justify="left", height=3,
             bg="#edf6f5", fg="#093640", anchor="w", padx=12).pack(fill="x", pady=6)
    pool = ThreadPoolExecutor(max_workers=1)
    running = None
    prompted = False

    def open_browser():
        nonlocal running
        if running is not None and running.poll() is None:
            message.set("NetSurf is already open. Switch to its window to sign in.")
            return
        try:
            running = launch()
            message.set("Sign in using NetSurf, then check again here.")
        except OSError:
            message.set("NetSurf could not start. Check that NetSurf GTK is installed.")

    def display(future):
        nonlocal prompted
        if not future.done():
            root.after(100, display, future)
            return
        button.configure(state="normal")
        state = future.result()
        if state == "disconnected":
            prompted = False
            message.set("Wi-Fi is disconnected. Choose a network in the desktop menu.")
        elif state == "portal":
            if not prompted:
                prompted = True
                open_browser()
            else:
                message.set("Sign-in is still required. Open NetSurf to continue.")
        elif state == "full":
            prompted = False
            message.set("Internet available. Close this window to continue.")
        else:
            message.set("Internet access is unconfirmed. Try opening NetSurf to sign in.")

    def start():
        button.configure(state="disabled")
        message.set("Checking the connection…")
        display(pool.submit(check))

    row = tk.Frame(frame, bg="white")
    row.pack(fill="x", pady=6)
    button = tk.Button(row, text="Check connection", command=start, bg="#076d69",
                       fg="white", relief="flat", padx=10, pady=6)
    button.pack(side="left")
    tk.Button(row, text="Guest Wi-Fi sign-in", command=open_browser, bg="#dcf2ee",
              fg="#093640", relief="flat", padx=10, pady=6).pack(side="left", padx=6)
    tk.Button(row, text="Close", command=root.destroy, bg="white", fg="#076d69",
              relief="flat", padx=10, pady=6).pack(side="right")
    root.bind("<Destroy>", lambda event: pool.shutdown(wait=False) if event.widget == root else None)
    return message, button


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run from your regular desktop account.")
    import tkinter as tk
    desktop = tk.Tk()
    window(desktop)
    desktop.mainloop()
