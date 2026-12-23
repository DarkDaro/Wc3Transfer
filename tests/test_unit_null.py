# -*- coding: utf-8 -*-
# tests/test_unit_null.py — самотест tool_unit_null (ссылки gg_unit_* вне doo -> null).
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tool_unit_null as t


def main():
    rc = t.selftest()
    if rc != 0:
        return rc
    print('test_unit_null: 1/1 OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
