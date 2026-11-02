import struct, io, os, sys

for path in (r'C:\AgentLetta\LG_v_0.9112dev\map\war3map.w3r',
             r'C:\AgentLetta\LOWWWW\map\war3map.w3r'):
    if not os.path.exists(path):
        print(path, ': нет')
        continue
    b = io.open(path, 'rb').read()
    ver, cnt = struct.unpack_from('<2I', b, 0)
    print('%s: размер %d, version %d, записей %d' % (path, len(b), ver, cnt))
    off = 8
    bad = 0
    for k in range(cnt):
        try:
            l, bo, r, t = struct.unpack_from('<4f', b, off); off += 16
            nl = struct.unpack_from('<i', b, off)[0]; off += 4
            if not (0 <= nl < 500):
                raise ValueError('nameLen %d' % nl)
            nm = b[off:off + nl].decode('utf-8', errors='surrogateescape'); off += nl
            extra = struct.unpack_from('<i', b, off)[0]; off += 4
            if k < 3:
                print('   %r (%.0f,%.0f)-(%.0f,%.0f) хвост i32=%d' % (nm, l, bo, r, t, extra))
        except Exception as e:
            bad += 1
            print('   запись %d: обрыв %s (offset %d)' % (k, e, off))
            break
    print('   разобрано чисто: %s, остаток %d' % (bad == 0, len(b) - off))
