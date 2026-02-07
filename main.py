import tkinter as tk
from tkinter import filedialog, messagebox, Listbox, Scrollbar, ttk
import threading
import os
import sys
import json
import subprocess
import winsound
import contextlib

# ==========================================
#              SETTINGS & CONSTANTS
# ==========================================
SETTINGS_FILE = "settings.json"

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"token": "", "output_dir": ""}

def save_settings(token, output_dir):
    data = {"token": token, "output_dir": output_dir}
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Failed to save settings: {e}")

# ==========================================
#              MAIN APPLICATION
# ==========================================
class AudioDiarizationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Voice/Video Diarization Tool V4 - (Auto Analysis + Batch Processing)")
        self.root.geometry("1000x800")
        
        # --- Variables ---
        self.settings = load_settings()
        self.analysis_cache = {}  # {file_path: {"result": diarization_result, "temp_wav": wav_path}}
        self.is_analyzing = False
        self.libs_loaded = False
        self.pipeline = None
        self.current_selected_file = None
        self.stop_requested = False
        
        # --- UI Setup ---
        self.setup_ui()

    def setup_ui(self):
        # 1. Top Panel (Token & Settings)
        frame_top = tk.Frame(self.root, pady=10)
        frame_top.pack(fill="x", padx=10)

        tk.Label(frame_top, text="Hugging Face Token:", font=("Arial", 10, "bold")).pack(anchor="w")
        self.entry_token = tk.Entry(frame_top, width=70)
        self.entry_token.insert(0, self.settings.get("token", ""))
        self.entry_token.pack(anchor="w", pady=2)
        
        tk.Label(frame_top, text="Output Directory:", font=("Arial", 10, "bold")).pack(anchor="w", pady=(10, 0))
        frame_out = tk.Frame(frame_top)
        frame_out.pack(fill="x", anchor="w")
        
        self.entry_out_dir = tk.Entry(frame_out, width=60)
        self.entry_out_dir.insert(0, self.settings.get("output_dir", os.getcwd()))
        self.entry_out_dir.pack(side="left", padx=(0, 10))
        
        tk.Button(frame_out, text="Browse...", command=self.select_folder).pack(side="left")

        # 2. Middle Panel (File List & Actions)
        frame_mid = tk.Frame(self.root, pady=10)
        frame_mid.pack(fill="both", expand=True, padx=10)

        # Left: File List
        frame_list = tk.Frame(frame_mid)
        frame_list.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        tk.Label(frame_list, text="Files to Process:", font=("Arial", 10, "bold")).pack(anchor="w")
        
        self.tree_files = ttk.Treeview(frame_list, columns=("Status"), show="tree headings", selectmode="browse")
        self.tree_files.heading("#0", text="File Path")
        self.tree_files.heading("Status", text="Analysis Status")
        self.tree_files.column("#0", width=400)
        self.tree_files.column("Status", width=150)
        self.tree_files.pack(side="left", fill="both", expand=True)
        
        scrollbar = Scrollbar(frame_list, orient="vertical", command=self.tree_files.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree_files.configure(yscrollcommand=scrollbar.set)
        self.tree_files.bind('<<TreeviewSelect>>', self.on_file_selected)

        # Right: Buttons
        frame_buttons = tk.Frame(frame_mid)
        frame_buttons.pack(side="right", fill="y", padx=10)
        
        tk.Button(frame_buttons, text="Add Files (+)", command=self.add_files, bg="#4CAF50", fg="white", width=25, height=2).pack(pady=5)
        tk.Button(frame_buttons, text="Clear List", command=self.clear_list, width=25).pack(pady=5)
        
        tk.Label(frame_buttons, text="--- AUTOMATION ---", font=("Arial", 8, "bold")).pack(pady=10)
        
        self.btn_batch_analyze = tk.Button(frame_buttons, text="BATCH ANALYZE
ALL FILES (START)", command=self.start_batch_analysis, bg="#2196F3", fg="white", font=("Arial", 10, "bold"), width=25, height=3)
        self.btn_batch_analyze.pack(pady=5)
        
        self.btn_stop = tk.Button(frame_buttons, text="Stop", command=self.stop_process, state="disabled", bg="#f44336", fg="white", width=25)
        self.btn_stop.pack(pady=5)

        # 3. Bottom Panel (Speaker Selection)
        self.lbl_status = tk.Label(self.root, text="Ready.", fg="blue", font=("Arial", 10))
        self.lbl_status.pack(pady=5)

        self.frame_speakers_container = tk.LabelFrame(self.root, text="Results & Actions (Select an analyzed file from list)", padx=10, pady=10)
        self.frame_speakers_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Scrollable area
        self.canvas = tk.Canvas(self.frame_speakers_container)
        self.scrollbar_spk = tk.Scrollbar(self.frame_speakers_container, orient="vertical", command=self.canvas.yview)
        self.frame_speakers_inner = tk.Frame(self.canvas)
        
        self.frame_speakers_inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas.create_window((0, 0), window=self.frame_speakers_inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar_spk.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar_spk.pack(side="right", fill="y")
        
        # --- Export Options ---
        self.frame_export_opts = tk.Frame(self.root, pady=5)
        self.frame_export_opts.pack(fill="x", padx=20)
        
        tk.Label(self.frame_export_opts, text="Trim Start (Seconds):", font=("Arial", 9, "bold")).pack(side="left")
        self.cmb_trim = ttk.Combobox(self.frame_export_opts, values=["0", "5", "10", "15"], width=5)
        self.cmb_trim.current(0) # Default 0
        self.cmb_trim.pack(side="left", padx=5)
        
        self.btn_save = tk.Button(self.root, text="Keep Selected Speakers, Save & Remove from List", command=self.save_and_remove, state="disabled", bg="#FF9800", fg="white", font=("Arial", 12, "bold"), pady=10)
        self.btn_save.pack(fill="x", padx=20, pady=10)

    # --- File Management ---
    def select_folder(self):
        d = filedialog.askdirectory()
        if d:
            self.entry_out_dir.delete(0, tk.END)
            self.entry_out_dir.insert(0, d)
            save_settings(self.entry_token.get(), d)

    def add_files(self):
        files = filedialog.askopenfilenames(filetypes=[("Media Files", "*.mp3 *.wav *.mp4 *.mkv *.flac *.avi *.mov")])
        for f in files:
            # Prevent duplicates
            exists = False
            for child in self.tree_files.get_children():
                if self.tree_files.item(child)["text"] == f:
                    exists = True
                    break
            if not exists:
                self.tree_files.insert("", "end", text=f, values=("Pending"))

    def clear_list(self):
        if self.is_analyzing:
            messagebox.showwarning("Warning", "Cannot clear list while analysis is running.")
            return
        
        # Clear temp files
        for path, data in self.analysis_cache.items():
            try:
                if os.path.exists(data["temp_wav"]):
                    os.remove(data["temp_wav"])
            except: pass
            
            if "previews" in data:
                for p_file in data["previews"]:
                    try:
                        if os.path.exists(p_file):
                            os.remove(p_file)
                    except: pass
            
        self.tree_files.delete(*self.tree_files.get_children())
        self.analysis_cache = {}
        self.current_selected_file = None
        self.ui_clear_speakers()

    def stop_process(self):
        self.stop_requested = True
        self.lbl_status.config(text="Stopping... Waiting for current file to finish.")

    # --- Events ---
    def on_file_selected(self, event):
        sel = self.tree_files.selection()
        if not sel:
            return
        
        item = self.tree_files.item(sel[0])
        f_path = item["text"]
        status = item["values"][0]
        self.current_selected_file = f_path
        
        self.ui_clear_speakers()
        
        if status == "Completed" and f_path in self.analysis_cache:
            self.ui_show_speakers_for_file(f_path)
            self.btn_save.config(state="normal")
            self.lbl_status.config(text=f"Selected: {os.path.basename(f_path)} (Results shown)")
        elif status == "Processing...":
            self.lbl_status.config(text=f"Selected: {os.path.basename(f_path)} (Currently analyzing...)")
            self.btn_save.config(state="disabled")
        else:
            self.lbl_status.config(text=f"Selected: {os.path.basename(f_path)} (Not analyzed yet)")
            self.btn_save.config(state="disabled")

    # --- Library Loading & Monkey Patching ---
    def load_libraries(self):
        if self.libs_loaded: return

        self.root.after(0, lambda: self.lbl_status.config(text="Loading AI libraries (PyTorch/Pyannote)..."))
        
        # --- MONKEY PATCHING FOR COMPATIBILITY ---
        import huggingface_hub
        huggingface_hub.hf_hub_download = lambda *a, **k: (k.update({"token": k.pop("use_auth_token")}) if "use_auth_token" in k else None, huggingface_hub.file_download.hf_hub_download(*a, **k))[1]
        huggingface_hub.snapshot_download = lambda *a, **k: (k.update({"token": k.pop("use_auth_token")}) if "use_auth_token" in k else None, huggingface_hub.file_download.snapshot_download(*a, **k))[1]

        import numpy as np
        if not hasattr(np, "NaN"): np.NaN = np.nan
        if not hasattr(np, "NAN"): np.NAN = np.nan

        import sys, types
        if "torchaudio.backend" not in sys.modules: sys.modules["torchaudio.backend"] = types.ModuleType("torchaudio.backend")
        if "torchaudio.backend.common" not in sys.modules: sys.modules["torchaudio.backend.common"] = types.ModuleType("torchaudio.backend.common"); sys.modules["torchaudio.backend.common"].AudioMetaData = type("AudioMetaData", (), {})

        import torchaudio
        import torch
        import soundfile as sf

        if not hasattr(torchaudio, "set_audio_backend"): torchaudio.set_audio_backend = lambda b: None
        if not hasattr(torchaudio, "get_audio_backend"): torchaudio.get_audio_backend = lambda: "soundfile"
        if not hasattr(torchaudio, "list_audio_backends"): torchaudio.list_audio_backends = lambda: ["soundfile"]

        _orig_load = torch.load
        def patched_load(*a, **k):
            if "weights_only" not in k or k["weights_only"] is None: k["weights_only"] = False
            return _orig_load(*a, **k)
        torch.load = patched_load

        def replacement_load(fp, **k):
            sf_k = {}
            if "frame_offset" in k: sf_k["start"] = k["frame_offset"]
            if "num_frames" in k: sf_k["stop"] = k["frame_offset"] + k["num_frames"]
            d, s = sf.read(str(fp), dtype='float32', **sf_k)
            t = torch.from_numpy(d)
            if t.ndim==1: t=t.unsqueeze(0)
            else: t=t.t()
            return t, s
        torchaudio.load = replacement_load

        def replacement_info(fp, **k):
            i = sf.info(str(fp))
            class AMD: 
                def __init__(self, s, f, c): self.sample_rate=s; self.num_frames=f; self.num_channels=c
            return AMD(i.samplerate, i.frames, i.channels)
        torchaudio.info = replacement_info
        
        self.libs_loaded = True

    # --- Batch Analysis ---
    def start_batch_analysis(self):
        token = self.entry_token.get().strip()
        if not token:
            messagebox.showerror("Error", "Please enter your Hugging Face Token.")
            return
        
        items = self.tree_files.get_children()
        if not items:
            return
            
        save_settings(token, self.entry_out_dir.get())
        
        self.is_analyzing = True
        self.stop_requested = False
        self.btn_batch_analyze.config(state="disabled")
        self.btn_stop.config(state="normal")
        
        threading.Thread(target=self.batch_process_thread, args=(token, items), daemon=True).start()

    def batch_process_thread(self, token, items):
        try:
            self.load_libraries()
            from pyannote.audio import Pipeline
            from huggingface_hub import login
            import torch

            login(token=token)
            
            if self.pipeline is None:
                self.root.after(0, lambda: self.lbl_status.config(text="Downloading/Loading Model (Pyannote 3.1)..."))
                self.pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1")
                if torch.cuda.is_available():
                    self.pipeline.to(torch.device("cuda"))

            for item_id in items:
                if self.stop_requested:
                    break
                
                vals = self.tree_files.item(item_id)["values"]
                if vals[0] == "Completed":
                    continue
                
                f_path = self.tree_files.item(item_id)["text"]
                
                self.root.after(0, lambda i=item_id: self.tree_files.set(i, column="Status", value="Processing..."))
                self.root.after(0, lambda p=f_path: self.lbl_status.config(text=f"Analyzing: {os.path.basename(p)}"))
                
                # 1. Conversion to WAV (16kHz Mono)
                base_name = os.path.splitext(os.path.basename(f_path))[0]
                temp_wav = os.path.join(os.getcwd(), f"temp_{base_name}_{int(os.times().system)}.wav")
                
                cmd = f'ffmpeg -y -i "{f_path}" -vn -acodec pcm_s16le -ar 16000 -ac 1 "{temp_wav}"'
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                subprocess.run(cmd, startupinfo=startupinfo, shell=True)
                
                if not os.path.exists(temp_wav):
                    self.root.after(0, lambda i=item_id: self.tree_files.set(i, column="Status", value="Error: Conversion Failed"))
                    continue
                
                # 2. Inference
                try:
                    diarization = self.pipeline(temp_wav)
                    
                    self.analysis_cache[f_path] = {
                        "result": diarization,
                        "temp_wav": temp_wav
                    }
                    
                    self.root.after(0, lambda i=item_id: self.tree_files.set(i, column="Status", value="Completed"))
                    
                    if self.current_selected_file == f_path:
                         self.root.after(0, lambda p=f_path: self.ui_show_speakers_for_file(p))
                         self.root.after(0, lambda: self.btn_save.config(state="normal"))

                except Exception as e:
                    self.root.after(0, lambda i=item_id, msg=str(e): self.tree_files.set(i, column="Status", value=f"Error: {msg[:20]}"))
            
            self.root.after(0, lambda: self.lbl_status.config(text="Batch processing finished/stopped."))

        except Exception as e:
            self.root.after(0, lambda msg=str(e): messagebox.showerror("Critical Error", msg))
        finally:
            self.is_analyzing = False
            self.root.after(0, lambda: self.btn_batch_analyze.config(state="normal"))
            self.root.after(0, lambda: self.btn_stop.config(state="disabled"))

    # --- UI Speaker Display ---
    def ui_clear_speakers(self):
        for w in self.frame_speakers_inner.winfo_children(): w.destroy()
        self.current_speakers_vars = {}

    def ui_show_speakers_for_file(self, f_path):
        self.ui_clear_speakers()
        
        data = self.analysis_cache.get(f_path)
        if not data: return
        
        diarization = data["result"]
        speakers = sorted(list(set(diarization.labels())))
        
        if not speakers:
            tk.Label(self.frame_speakers_inner, text="No speech detected.", fg="red").pack()
            return
            
        tk.Label(self.frame_speakers_inner, text=f"File: {os.path.basename(f_path)}", font=("Arial", 10, "underline")).pack(anchor="w")
        tk.Label(self.frame_speakers_inner, text="Select Speakers to KEEP:", font=("Arial", 9, "bold")).pack(anchor="w", pady=5)
        
        self.current_speakers_vars = {}
        
        for spk in speakers:
            f = tk.Frame(self.frame_speakers_inner, relief="groove", borderwidth=1, padx=5, pady=5)
            f.pack(fill="x", pady=2)
            
            var = tk.BooleanVar(value=False)
            self.current_speakers_vars[spk] = var
            
            tk.Checkbutton(f, text=spk, variable=var, font=("Arial", 10, "bold")).pack(side="left")
            
            tk.Button(f, text="▶ Preview", command=lambda s=spk, p=f_path: self.preview_speaker(s, p), bg="#DDDDDD").pack(side="right")

    def preview_speaker(self, speaker, f_path):
        try:
            data = self.analysis_cache.get(f_path)
            if not data: return
            
            if "previews" not in data:
                data["previews"] = []
            
            temp_wav = data["temp_wav"]
            cache_preview = f"prev_{os.path.basename(temp_wav)}_{speaker}.wav"
            
            if cache_preview not in data["previews"]:
                data["previews"].append(cache_preview)
            
            if os.path.exists(cache_preview):
                winsound.PlaySound(cache_preview, winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            
            # Find a segment for this speaker
            segment = None
            for t, _, s in data["result"].itertracks(yield_label=True):
                if s == speaker:
                    segment = t
                    break
            
            if segment:
                start = segment.start
                dur = min(20.0, segment.end - segment.start)
                
                cmd = f'ffmpeg -y -ss {start} -t {dur} -i "{temp_wav}" "{cache_preview}"'
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                subprocess.run(cmd, startupinfo=startupinfo, shell=True)
                
                if os.path.exists(cache_preview):
                    winsound.PlaySound(cache_preview, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # --- Save & Export ---
    def save_and_remove(self):
        f_path = self.current_selected_file
        if not f_path or f_path not in self.analysis_cache:
            return
            
        keep = [s for s, v in self.current_speakers_vars.items() if v.get()]
        if not keep:
            messagebox.showwarning("Warning", "No speakers selected!")
            return
            
        trim_val = 0.0
        try:
            trim_val = float(self.cmb_trim.get())
        except:
            trim_val = 0.0 
        
        self.btn_save.config(state="disabled")
        threading.Thread(target=self.save_thread, args=(f_path, keep, trim_val), daemon=True).start()

    def save_thread(self, f_path, keep_speakers, trim_seconds=0.0):
        try:
            self.root.after(0, lambda: self.lbl_status.config(text="Processing and saving..."))
            
            data = self.analysis_cache[f_path]
            temp_wav = data["temp_wav"]
            diarization = data["result"]
            
            from pydub import AudioSegment
            audio = AudioSegment.from_wav(temp_wav)
            final = AudioSegment.empty()
            
            turns = []
            for t, _, s in diarization.itertracks(yield_label=True):
                if s in keep_speakers:
                    turns.append((t.start, t.end))
            turns.sort(key=lambda x: x[0])
            
            # Merge Overlaps
            merged_turns = []
            if turns:
                curr_start, curr_end = turns[0]
                for i in range(1, len(turns)):
                    next_start, next_end = turns[i]
                    if next_start < curr_end: 
                        curr_end = max(curr_end, next_end)
                    else:
                        merged_turns.append((curr_start, curr_end))
                        curr_start, curr_end = next_start, next_end
                merged_turns.append((curr_start, curr_end))
            
            for s, e in merged_turns:
                final += audio[int(s*1000):int(e*1000)]
            
            if trim_seconds > 0:
                trim_ms = int(trim_seconds * 1000)
                if len(final) > trim_ms:
                    final = final[trim_ms:]
                else:
                    final = AudioSegment.empty() 
                
            out_dir = self.entry_out_dir.get()
            if not os.path.exists(out_dir): os.makedirs(out_dir)
            
            name = os.path.splitext(os.path.basename(f_path))[0] + "_EDITED.wav"
            out_path = os.path.join(out_dir, name)
            
            final.export(out_path, format="wav")
            
            self.root.after(0, lambda: self.post_save_cleanup(f_path))
            self.root.after(0, lambda: messagebox.showinfo("Success", f"Saved:
{out_path}"))
            
        except Exception as e:
            self.root.after(0, lambda msg=str(e): messagebox.showerror("Error", msg))
            self.root.after(0, lambda: self.btn_save.config(state="normal"))

    def post_save_cleanup(self, f_path):
        for item in self.tree_files.get_children():
            if self.tree_files.item(item)["text"] == f_path:
                self.tree_files.delete(item)
                break
        
        if f_path in self.analysis_cache:
            data = self.analysis_cache[f_path]
            temp = data["temp_wav"]
            try: os.remove(temp)
            except: pass
            
            if "previews" in data:
                for p_file in data["previews"]:
                    try:
                        if os.path.exists(p_file):
                            os.remove(p_file)
                    except: pass
            
            del self.analysis_cache[f_path]
        
        self.current_selected_file = None
        self.ui_clear_speakers()
        self.btn_save.config(state="disabled")
        self.lbl_status.config(text="Done. Ready for next file.")

if __name__ == "__main__":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except: pass
    root = tk.Tk()
    app = AudioDiarizationApp(root)
    root.mainloop()