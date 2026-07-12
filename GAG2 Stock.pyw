# -*- coding: utf-8 -*-
# No console opener
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stock_gui

stock_gui.main()
