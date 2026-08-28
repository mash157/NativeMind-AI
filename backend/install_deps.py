import subprocess
import sys

print("Installing PyMuPDF...")
result = subprocess.run(
    [sys.executable, "-m", "pip", "install", "PyMuPDF>=1.24.0"],
    capture_output=True, text=True
)
print(result.stdout)
if result.returncode != 0:
    print("STDERR:", result.stderr)
else:
    print("SUCCESS: PyMuPDF installed")

# Verify
try:
    import fitz
    print(f"PyMuPDF version: {fitz.version}")
except ImportError:
    print("FAILED: Could not import fitz")
