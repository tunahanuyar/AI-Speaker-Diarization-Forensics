# AI Speaker Diarization & Audio Forensics Tool 🎙️

An advanced desktop application for automated speaker identification, separation (diarization), and audio editing using **PyTorch** and **Pyannote Audio**.

## 🧠 Core Capabilities

- **Speaker Diarization:** Automatically detects "who spoke when" in any audio or video file using state-of-the-art neural networks.
- **Forensic Audio Splitting:** Allows users to isolate specific speakers and export a clean audio track containing only their voice.
- **Batch Processing:** Multithreaded engine to process massive lists of audio files sequentially without user intervention.
- **Format Agnostic:** Built-in FFmpeg integration converts almost any media format (MP4, MKV, AVI, FLAC) to 16kHz WAV for analysis.
- **Interactive UI:** visualize speaker segments, preview specific voices before exporting, and manage large datasets.

## 🛠 Tech Stack

- **AI Model:** [Pyannote Audio 3.1](https://github.com/pyannote/pyannote-audio) (Running on PyTorch)
- **Audio Processing:** FFmpeg & Pydub
- **GUI:** Tkinter (Python Native)
- **Hugging Face Hub:** For secure model authentication and downloading.

## 🚀 Installation

### Prerequisites
1. **FFmpeg:** Must be installed and added to system PATH.
2. **Hugging Face Account:** You need to accept user conditions for `pyannote/speaker-diarization-3.1` and generate an access token.

### Setup
```bash
pip install -r requirements.txt
```

### Usage
1. Run the application:
   ```bash
   python main.py
   ```
2. Enter your **Hugging Face Token**.
3. Select an Output Directory.
4. Add audio/video files and click **"BATCH ANALYZE"**.
5. Once finished, select a file to see detected speakers.
6. Check the boxes of speakers you want to **KEEP** and click Save.

## 🏗 Engineering Notes

- **Monkey Patching:** The codebase includes specific patches to ensure compatibility between `torchaudio` backend handling and Windows environments.
- **Memory Management:** Implements aggressive cache clearing for temporary WAV files to handle long-duration analysis sessions without storage overflow.

---
*Developed for research and forensic audio analysis purposes.*
