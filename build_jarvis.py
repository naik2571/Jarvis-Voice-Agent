"""
build_jarvis.py — One-click Jarvis AI build script
Run this from the jarvis/ directory:
    python build_jarvis.py

Output: dist/Jarvis/Jarvis.exe  (+ all supporting files)
Distribute: zip the entire dist/Jarvis/ folder.
"""
import os
import sys
import shutil
import subprocess
import time

SRC = os.path.dirname(os.path.abspath(__file__))

def banner(msg):
    print(f"\n{'='*60}")
    print(f"  {msg}")
    print(f"{'='*60}")

def check(cmd, label):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌  {label} failed:\n{result.stderr}")
        sys.exit(1)
    print(f"✅  {label}")

# ─────────────────────────────────────────────────────────────────────────────
banner("Pre-build checks")
# ─────────────────────────────────────────────────────────────────────────────
print(f"Python: {sys.version}")
print(f"Source: {SRC}")

# Ensure PyInstaller is available
try:
    import PyInstaller
    print(f"✅  PyInstaller {PyInstaller.__version__}")
except ImportError:
    print("❌  PyInstaller not found. Run: pip install pyinstaller")
    sys.exit(1)

spec_path = os.path.join(SRC, "jarvis.spec")
if not os.path.exists(spec_path):
    print("❌  jarvis.spec not found in", SRC)
    sys.exit(1)
print("✅  jarvis.spec found")

# ─────────────────────────────────────────────────────────────────────────────
banner("Cleaning old build artefacts")
# ─────────────────────────────────────────────────────────────────────────────
for folder in ["build", os.path.join("dist", "Jarvis")]:
    full = os.path.join(SRC, folder)
    if os.path.isdir(full):
        shutil.rmtree(full)
        print(f"   Deleted: {folder}/")

# ─────────────────────────────────────────────────────────────────────────────
banner("Running PyInstaller")
# ─────────────────────────────────────────────────────────────────────────────
t0 = time.time()
result = subprocess.run(
    [sys.executable, "-m", "PyInstaller", "--clean", spec_path],
    cwd=SRC
)
elapsed = time.time() - t0

if result.returncode != 0:
    print("\n❌  PyInstaller failed — see output above for details.")
    sys.exit(1)

print(f"\n✅  PyInstaller completed in {elapsed:.0f}s")

# ─────────────────────────────────────────────────────────────────────────────
banner("Post-build: copying extra files into dist/Jarvis/")
# ─────────────────────────────────────────────────────────────────────────────
dist_dir = os.path.join(SRC, "dist", "Jarvis")

# Copy .env.template so user knows what keys to enter (wizard will create real .env)
env_template = os.path.join(dist_dir, ".env.template")
with open(env_template, "w") as f:
    f.write("# Jarvis AI Configuration — filled in by the Setup Wizard on first launch\n")
    f.write("GEMINI_API_KEY=\n")
    f.write("NGROK_AUTH_TOKEN=\n")
    f.write("NGROK_DOMAIN=\n")
    f.write("JARVIS_PIN=\n")
print("   Copied .env.template")

# Copy icon if it exists
icon = os.path.join(SRC, "icon.ico")
if os.path.exists(icon):
    shutil.copy(icon, dist_dir)
    print("   Copied icon.ico")

# Create empty media/ folder
os.makedirs(os.path.join(dist_dir, "media"), exist_ok=True)
print("   Created media/ folder")

# ─────────────────────────────────────────────────────────────────────────────
banner("Build Summary")
# ─────────────────────────────────────────────────────────────────────────────
total_bytes = sum(
    os.path.getsize(os.path.join(dp, f))
    for dp, dn, filenames in os.walk(dist_dir)
    for f in filenames
)
total_mb = total_bytes / 1_000_000

print(f"  Output folder : dist/Jarvis/")
print(f"  Total size    : {total_mb:.0f} MB")
print(f"  Main exe      : dist/Jarvis/Jarvis.exe")
print(f"  Build time    : {elapsed:.0f} seconds")
print()
print("📦  To distribute: zip the entire dist/Jarvis/ folder.")
print("    Users run Jarvis.exe — the Setup Wizard handles everything else.")
print()

# Warn about expected additional downloads for end users
print("⚠   Remind users they will need internet on first launch (~1.25 GB to ~2.5 GB):")
print("    • Ollama runtime      ~85 MB")
print("    • LLaMA 3.2 model     ~730 MB (1B) or ~2.0 GB (3B auto-selected)")
print("    • Playwright Chromium ~280 MB")
print("    • FastEmbed NLP model ~130 MB")
print("    • Ngrok binary        ~20 MB")
print("    Total disk needed: ~1.9 GB (for 1B) or ~3.2 GB (for 3B)")
