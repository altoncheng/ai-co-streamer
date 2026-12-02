"""List mics, speakers and monitors: run.bat devices  (or PYTHONPATH=src python -m cohost.devices)"""

import mss
import sounddevice as sd

devices = sd.query_devices()
print("Microphones (MIC_DEVICE):")
for i, d in enumerate(devices):
    if d["max_input_channels"] > 0:
        print(f"  {i}: {d['name']}")
print("\nOutputs (OUTPUT_DEVICES):")
for i, d in enumerate(devices):
    if d["max_output_channels"] > 0:
        print(f"  {i}: {d['name']}")
print("\nMonitors (SCREEN_MONITOR):")
with getattr(mss, "MSS", mss.mss)() as sct:
    for i, m in enumerate(sct.monitors[1:], start=1):
        print(f"  {i}: {m['width']}x{m['height']} at ({m['left']}, {m['top']})")
