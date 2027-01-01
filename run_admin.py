import os
import sys
import runpy
from pathlib import Path
from bluepeak_mode import claim_mode

if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent
    os.chdir(BASE_DIR)
    try:
        claim_mode("maintenance")

    except RuntimeError as error:
        print(error)
        sys.exit(1)

    sys.argv = [
        "streamlit",
        "run",
        "admin/dashboard.py",
        "--global.developmentMode=false",
        "--server.address=127.0.0.1",
        "--server.port=8502",
        "--server.fileWatcherType=none",
        "--server.maxUploadSize=2",
        "--browser.gatherUsageStats=false"
    ]
    runpy.run_module(
        "streamlit",
        run_name="__main__"
    )