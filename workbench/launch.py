"""Windows launcher for the bundled synthetic demo."""
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import webbrowser

if __name__ == "__main__":
    dest = Path.home() / "Documents" / "ResearchLab" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    subprocess.run([sys.executable, "-X", "utf8", Path(__file__).with_name("build.py"),
                    "--demo", dest], check=True)
    webbrowser.open((dest / "workbench.html").as_uri())
