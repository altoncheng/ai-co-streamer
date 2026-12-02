"""Checks .env for common paste mistakes and tests the API key. Never prints the values.

Run:  .venv\\Scripts\\python experiments\\check_env.py
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
raw = (ROOT / ".env").read_bytes()
if raw.startswith(b"\xef\xbb\xbf"):
    print("PROBLEM: .env starts with a hidden BOM character, so run.bat can't see the first line.")
    print("  Fix: in Notepad, File > Save As > Encoding: UTF-8 (not 'UTF-8 with BOM').")
text = raw.decode("utf-8-sig", errors="replace")

key = None
for n, line in enumerate(text.splitlines(), 1):
    if not line.strip() or line.lstrip().startswith("#"):
        continue
    name, sep, value = line.partition("=")
    problems = []
    if not sep:
        problems.append("no '=' on this line")
    if name != name.strip():
        problems.append("spaces around the name")
    if value != value.strip():
        problems.append("spaces before/after the value")
    if value.strip()[:1] in "\"'" and value.strip():
        problems.append("value is in quotes (remove them)")
    print(f"line {n}: {name.strip() or '(blank)'} = <{len(value.strip())} characters hidden>"
          + (f"   PROBLEM: {', '.join(problems)}" if problems else ""))
    if name.strip() == "ANTHROPIC_API_KEY":
        key = value.strip().strip("\"'")

if key is None:
    raise SystemExit("PROBLEM: no ANTHROPIC_API_KEY line found.")
if key in ("", "sk-ant-..."):
    raise SystemExit("PROBLEM: ANTHROPIC_API_KEY is still empty / the placeholder.")
if not key.startswith("sk-ant-"):
    print("PROBLEM: the key should start with 'sk-ant-'. Part of it may be missing.")
if " " in key or "\t" in key:
    print("PROBLEM: the key has a space in the middle.")

import anthropic

try:
    anthropic.Anthropic(api_key=key).models.list(limit=1)
    print("API key works.")
except anthropic.AuthenticationError:
    print("API says: key not valid. Copy it again (or make a new one) at platform.claude.com.")
except anthropic.PermissionDeniedError as e:
    print(f"API says: permission denied ({e.message}).")
except anthropic.APIStatusError as e:
    print(f"API error {e.status_code}: {e.message}")
except anthropic.APIConnectionError:
    print("Couldn't reach the API (internet/firewall).")
