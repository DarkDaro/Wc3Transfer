import struct, io

b = io.open(r'C:\AgentLetta\LOWWWW\map\war3map.w3r', 'rb').read()
i1 = b.find(b'10MID\x00')
i2 = b.find(b'10MIDEX\x00')
i3 = b.find(b'11OGR\x00')
print('имена на', i1, i2, i3)
# между i1+6 и i2: байты хвоста записи 1
print('хвост записи 1 (len %d):' % (i2 - i1 - 6), ' '.join('%02x' % x for x in b[i1 + 6:i2]))
# у записи 2: float-блок перед именем
print('запись 2 до имени (%d байт):' % 24, ' '.join('%02x' % x for x in b[i2 - 24:i2]))
