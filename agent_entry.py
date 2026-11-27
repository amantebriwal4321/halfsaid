"""Entry point for the harness:  python kit/evaluate.py --agent agent_entry.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from halfsaid.agent import Agent  # noqa: E402,F401
