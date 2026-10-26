# -*- coding: utf-8 -*-
# 26.10: сборка Wc3Transfer в единый .exe (PyInstaller, py -3.14).
# Требования (DEVELOPMENT п.9, roadmap): --onefile --windowed,
# --collect-all customtkinter (темы), cfg рядом с exe, не внутри.
import os, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'Wc3Transfer'
OUT = os.path.join(HERE, 'dist', NAME + '.exe')

cmd = [
    sys.executable, '-m', 'PyInstaller',
    '--onefile', '--windowed',
    '--name', NAME,
    '--collect-all', 'customtkinter',
    '--distpath', os.path.join(HERE, 'dist'),
    '--workpath', os.path.join(HERE, 'build'),
    '--specpath', os.path.join(HERE, 'build'),
    '--noconfirm',
    # иконка опционально: --icon, если появится assets/icon.ico
    os.path.join(HERE, 'transfer_gui_ctk.py'),
]
print('СБОРКА:', ' '.join(cmd))
r = subprocess.run(cmd, cwd=HERE)
if r.returncode != 0:
    print('СБОРКА ПРОВАЛЕНА, код', r.returncode)
    sys.exit(r.returncode)
print('OK:', OUT, os.path.getsize(OUT), 'байт')
