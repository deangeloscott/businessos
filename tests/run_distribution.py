#!/usr/bin/env python3
import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from validate_distribution import validate_distribution
validate_distribution()
