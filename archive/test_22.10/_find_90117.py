# 22.10: байтовый поиск '90117' по всей Designer папке карт (включая бинарники)
import os, sys

root = r'C:\AgentLetta\LOWSTOBVO'
pats = [b'90117', '90117'.encode('utf-16-le'), b'9011\x00', b'\xd9\x01' ]
hits = []
for dirpath, dirs, files in os.walk(root):
    for f in files:
        p = os.path.join(dirpath, f)
        try:
            data = open(p, 'rb').read()
        except OSError as e:
            print('skip', p, e)
            continue
        if b'90117' in data:
            hits.append((p, 'ascii'))
        if '90117'.encode('utf-16-le') in data:
            hits.append((p, 'utf16'))
for p, k in hits:
    print(k, p)
print('всего попаданий:', len(hits))
