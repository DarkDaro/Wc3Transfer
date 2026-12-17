# 22.10: инвентаризация виджетов GUI — кнопки/галочки/поля/обработчики
import re, io, sys

src = io.open('transfer_gui_ctk.py', encoding='utf-8').read()

print('=== Кнопки (text -> command) ===')
for m in re.finditer(r'CTkButton\((.*?)command=(self\.\w+)', src, re.S):
    body = m.group(1)
    tm = re.search(r'text=["\']([^"\']*)', body)
    print('%-45s -> %s' % ((tm.group(1)[:44] if tm else '?'), m.group(2)))

print()
print('=== Кнопки без command ===')
for m in re.finditer(r'CTkButton\(([^)]*)\)', src, re.S):
    if 'command=' not in m.group(1):
        tm = re.search(r'text=["\']([^"\']*)', m.group(1))
        print(' {%s}' % ((tm.group(1)[:60] if tm else m.group(1)[:60].replace('\n', ' '))))

print()
print('=== Галочки (text -> variable) ===')
for m in re.finditer(r'CTkCheckBox\((.*?)variable=(self\.\w+)', src, re.S):
    tm = re.search(r'text=["\']([^"\']*)', m.group(1))
    print('%-45s -> %s' % ((tm.group(1)[:44] if tm else '?'), m.group(2)))

print()
print('=== Entry-поля (self.x) ===')
print(sorted(set(re.findall(r'self\.(e_\w+)\s*=', src))))

print()
print('=== Segmented/Option/Combo ===')
for m in re.finditer(r'CTk(SegmentedButton|OptionMenu|ComboBox)\((.*?)variable=(self\.\w+)', src, re.S):
    print(m.group(1), '->', m.group(3))

# 22.10: дополнение — радиокнопки, Texbox, вкладки, сегменты с command
print()
print('=== Радиокнопки (variable/value) ===')
for m in re.finditer(r'CTkRadioButton\((.*?variable=(\w+).*?value=(\w+))', src, re.S):
    tm = re.search(r"text=['\"]([^'\"]*)", m.group(1))
    print('%-46s variable=%s value=%s' % ((tm.group(1)[:44] if tm else '?'),
                                          m.group(2), m.group(3)))

print()
print('=== CTkTextbox / Slider / Scrollbar ===')
for m in re.finditer(r'CTk(Textbox|Slider|Scrollbar)\((.*?)', src):
    if 'filedialog' not in m.group(2):
        pass
print(sorted(set(re.findall(r'self\.(t_\w+)\s*=', src))))

print()
print('=== Сегменты с command ===')
for m in re.finditer(r'CTkSegmentedButton\(\s*(\w+),[^)]*command=(self\.\w+|lambda[^)]*)', src, re.S):
    print(m.group(1), '->', m.group(2))
print('сегменты:', re.findall(r'self\.(?:theme_seg|mode_seg|header_seg|folders_seg)\b', src))

print()
print('=== Вкладки CTkTabview ===')
print(re.findall(r'tabview\.add\((["\'][^"\']*["\'])\)', src))
