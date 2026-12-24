# -*- coding: utf-8 -*-
# 26.10: сборка Wc3Transfer в единый .exe (PyInstaller, py -3.14).
# Требования (DEVELOPMENT п.9, roadmap): --onefile --windowed,
# --collect-all customtkinter (темы), cfg рядом с exe, не внутри.
# 25.12: -h/--help до запуска сборки, main() под __main__-гардом.
import os, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'Wc3Transfer'
OUT = os.path.join(HERE, 'dist', NAME + '.exe')
USAGE = (
    'Запуск: python build_exe.py\n'
    'Собирает dist/Wc3Transfer.exe через PyInstaller (--onefile --windowed,\n'
    '--collect-all customtkinter); запускает сборку, а не только план.\n'
    'Флаги: -h, --help — эта справка.\n'
)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if '-h' in argv or '--help' in argv:
        print(USAGE, end='')
        return 0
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
        return r.returncode
    print('OK:', OUT, os.path.getsize(OUT), 'байт')
    return 0


if __name__ == '__main__':
    rc = main()
    if rc:
        sys.exit(rc)
