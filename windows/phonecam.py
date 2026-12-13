import json, os, subprocess, threading, time, urllib.request
import tkinter as tk
import customtkinter as ctk
import cv2, numpy as np, pyvirtualcam
from PIL import Image, ImageTk

CFG = os.path.join(os.environ.get("APPDATA", "."), "PhoneCam.json")
ctk.set_appearance_mode("dark")
root = ctk.CTk(fg_color="#000000"); root.title("Virtual Webcam"); root.geometry("1120x700")
try: root.iconbitmap(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico"))
except Exception: pass
try: saved = json.load(open(CFG))
except Exception: saved = {}
def has_obs():
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}")); return True
    except Exception: return False
def var(name, default, cls=tk.StringVar): return cls(value=saved.get(name, default))

v = dict(ip=var("ip", ""), pin=var("pin", ""), camera=var("camera", "Back"),
         phone=var("phone", "1280x720"), out=var("out2", "Auto"),
         rotate=var("rot", "Auto"), fit=var("fit", "Fit"),
         mirror=var("mirror", False, tk.BooleanVar), flip=var("flip", False, tk.BooleanVar),
         torch=var("torch", False, tk.BooleanVar), quality=var("quality", 75, tk.IntVar),
         zoom=var("zoom", 100, tk.IntVar), panx=var("panx", 50, tk.IntVar),
         vcam=var("vcam3", "OBS" if has_obs() else "Virtual Webcam"), pmirror=var("pmirror", True, tk.BooleanVar), pany=var("pany", 50, tk.IntVar), bright=var("bright", 0, tk.IntVar),
         contrast=var("contrast", 100, tk.IntVar))
state = {"pz": 100, "rot": 0, "run": False, "frame": None, "preview": None, "msg": "Enter the IP and PIN, then press Connect", "s": {}}

def url(path, extra=""):
    return f"http://{state['s']['ip'].strip()}:8080/{path}?k={state['s']['pin'].strip()}{extra}"

def send(*keys):
    if not state["run"]: return
    state["s"] = s = {k: x.get() for k, x in v.items()}
    w, h = s["phone"].split("x")
    q = dict(camera=f"&cam={int(s['camera']=='Front')}", phone=f"&w={w}&h={h}", quality=f"&q={s['quality']}", torch=f"&torch={int(s['torch'])}")
    u = url("set", "".join(q[k] for k in (keys or q)))
    def go():
        try: urllib.request.urlopen(u, timeout=3).read()
        except Exception as e: state["msg"] = f"Could not apply the setting on the phone: {e}"
    threading.Thread(target=go, daemon=True).start()

def receive():
    while state["run"]:
        try:
            with urllib.request.urlopen(url("video"), timeout=5) as r:
                while state["run"]:
                    line = r.readline()
                    if not line: break
                    if line.lower().startswith(b"x-rotate:"): state["rot"] = int(line.split(b":")[1])
                    if line.lower().startswith(b"x-zoom:"): state["pz"] = int(line.split(b":")[1])
                    if line.lower().startswith(b"content-length:"):
                        n = int(line.split(b":")[1]); r.readline()
                        state["frame"] = r.read(n)
        except Exception as e:
            state["msg"] = f"Unable to connect: {e}"; time.sleep(1)

def process(img, s, W, H):
    r = {"90": cv2.ROTATE_90_CLOCKWISE, "180": cv2.ROTATE_180, "270": cv2.ROTATE_90_COUNTERCLOCKWISE}
    if s["rotate"] in r: img = cv2.rotate(img, r[s["rotate"]])
    if s["mirror"]: img = cv2.flip(img, 1)
    if s["flip"]: img = cv2.flip(img, 0)
    h, w = img.shape[:2]; z = s["zoom"] / 100
    cw, ch = int(w / z), int(h / z)
    x, y = (w - cw) * s["panx"] // 100, (h - ch) * s["pany"] // 100
    img = img[y:y+ch, x:x+cw]
    img = cv2.convertScaleAbs(img, alpha=s["contrast"] / 100, beta=s["bright"])
    k = (max if s["fit"] == "Fill" else min)(W / cw, H / ch)
    img = cv2.resize(img, (max(1, round(cw * k)), max(1, round(ch * k))))
    h, w = img.shape[:2]
    img = img[max(0, (h-H)//2):][:H, max(0, (w-W)//2):][:, :W]
    h, w = img.shape[:2]
    out = np.zeros((H, W, 3), np.uint8)
    out[(H-h)//2:(H-h)//2+h, (W-w)//2:(W-w)//2+w] = img
    return out

def output():
    cam = None; size = None; last = None; fixed = None
    try:
        while state["run"]:
            s = state["s"]; data = state["frame"]
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
            if img is None:
                time.sleep(0.03); continue
            if s["rotate"] == "Auto": s = dict(s, rotate=str(state["rot"]))
            s = dict(s, zoom=s["zoom"] * state["pz"] // 100)
            if s["out"] == "Auto":
                h, w = img.shape[:2]
                if s["rotate"] in ("90", "270"): w, h = h, w
                W, H = w // 4 * 4, h // 4 * 4
            else:
                W, H = map(int, s["out"].split("x"))
            last = process(img, s, W, H); state["preview"] = last
            if size != (W, H, s["vcam"]):
                if cam: cam.close()
                cam = pyvirtualcam.Camera(W, H, 30, fmt=pyvirtualcam.PixelFormat.BGR, backend="obs" if s["vcam"] == "OBS" else "unitycapture")
                size = (W, H, s["vcam"])
            state["msg"] = "● LIVE  —  Select this camera in your call app: " + ("OBS Virtual Camera" if s["vcam"] == "OBS" else "Virtual Webcam")
            cam.send(last); cam.sleep_until_next_frame()
    except Exception as e:
        state["msg"] = f"Virtual camera error: {e}"; state["run"] = False
    finally:
        if cam: cam.close()

def connect():
    if state["run"]:
        state["run"] = False; btn.configure(text="Connect"); state["msg"] = "Disconnected"; return
    state.update(run=True, frame=None, s={k: x.get() for k, x in v.items()})
    btn.configure(text="Disconnect"); state["msg"] = "Connecting..."
    send()
    for f in (receive, output): threading.Thread(target=f, daemon=True).start()

ACC = "#2F81F7"
root.grid_columnconfigure(1, weight=1); root.grid_rowconfigure(0, weight=1)
side = ctk.CTkScrollableFrame(root, width=330, fg_color="#000000"); side.grid(row=0, column=0, sticky="ns", padx=8, pady=8)
def card(title):
    f = ctk.CTkFrame(side, fg_color="#0E0E10", corner_radius=14); f.pack(fill="x", pady=5)
    ctk.CTkLabel(f, text=title, font=("Segoe UI", 13, "bold"), text_color=ACC).pack(anchor="w", padx=12, pady=(8, 2))
    return f
def row(f, label):
    r = ctk.CTkFrame(f, fg_color="transparent"); r.pack(fill="x", padx=12, pady=4)
    ctk.CTkLabel(r, text=label, width=90, anchor="w").pack(side="left")
    return r
def seg(f, label, key, values):
    ctk.CTkSegmentedButton(row(f, label), values=values, variable=v[key], command=lambda _: send(key) if key == "camera" else None).pack(side="right", fill="x", expand=True)
def menu(f, label, key, values):
    ctk.CTkOptionMenu(row(f, label), values=values, variable=v[key], command=lambda _: send(key) if key == "phone" else None).pack(side="right", fill="x", expand=True)
def slider(f, label, key, a, b):
    r = row(f, label)
    ctk.CTkLabel(r, textvariable=v[key], width=36).pack(side="right")
    c = ctk.CTkSlider(r, from_=a, to=b, number_of_steps=b-a, variable=v[key], width=130); c.pack(side="right", fill="x", expand=True)
    if key == "quality": c.bind("<ButtonRelease-1>", lambda e: send(key))
def switch(f, label, key):
    ctk.CTkSwitch(row(f, label), text="", variable=v[key], command=lambda: send(key) if key == "torch" else None).pack(side="right")
sizes = ["640x480", "1280x720", "1920x1080"]
f = card("CONNECTION")
for label, key in (("Phone IP", "ip"), ("PIN", "pin")):
    ctk.CTkEntry(row(f, label), textvariable=v[key]).pack(side="right", fill="x", expand=True)
btn = ctk.CTkButton(f, text="Connect", height=38, command=connect); btn.pack(fill="x", padx=12, pady=10)
f = card("CAMERA"); seg(f, "Lens", "camera", ["Back", "Front"]); menu(f, "Capture", "phone", sizes); slider(f, "Quality", "quality", 30, 95); switch(f, "Torch", "torch")
f = card("VIRTUAL CAMERA"); seg(f, "Output to", "vcam", ["Virtual Webcam", "OBS"])
f = card("FRAME"); seg(f, "Rotate", "rotate", ["Auto", "0", "90", "180", "270"]); seg(f, "Scale", "fit", ["Fit", "Fill"]); menu(f, "Output", "out", ["Auto"] + sizes + ["720x1280", "1080x1920"]); switch(f, "Mirror", "mirror"); switch(f, "Selfie view", "pmirror"); switch(f, "Upside down", "flip")
f = card("CROP & ZOOM"); slider(f, "Zoom %", "zoom", 100, 400); slider(f, "Left / Right", "panx", 0, 100); slider(f, "Up / Down", "pany", 0, 100)
f = card("COLOR"); slider(f, "Brightness", "bright", -80, 80); slider(f, "Contrast %", "contrast", 50, 200)
view = tk.Label(root, bg="#000000", fg="#555555", text="Virtual Webcam", font=("Segoe UI", 18)); view.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
status = ctk.CTkLabel(root, text="", wraplength=900); status.grid(row=1, column=0, columnspan=2, pady=8)

def tick():
    if state["run"]: state["s"] = {k: x.get() for k, x in v.items()}
    else: btn.configure(text="Connect")
    if state["preview"] is not None:
        shown = cv2.flip(state["preview"], 1) if v["pmirror"].get() else state["preview"]
        im = Image.fromarray(cv2.cvtColor(shown, cv2.COLOR_BGR2RGB))
        im.thumbnail((max(200, view.winfo_width()-8), max(200, view.winfo_height()-8)))
        view.img = ImageTk.PhotoImage(im); view.configure(image=view.img)
    status.configure(text=state["msg"]); root.after(40, tick)

def close():
    state["run"] = False
    json.dump({{"out": "out2", "rotate": "rot", "vcam": "vcam3"}.get(k, k): x.get() for k, x in v.items()}, open(CFG, "w"))
    time.sleep(0.2); root.destroy()
root.protocol("WM_DELETE_WINDOW", close); tick(); root.mainloop()
