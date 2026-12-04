#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Demonstration : execute des fonctions CRC/checksum du firmware SMEG+ (NAV)
et compare le resultat a une implementation de reference Python."""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smegemu import SmegEmu  # noqa: E402


def crc16_ref(data, init):
    """CRC-16 reflechi, polynome 0xA001 (init 0 = CRC-16/ARC, 0xFFFF = MODBUS)."""
    crc = init
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def main():
    emu = SmegEmu(verbose=False)
    samples = [b'123456789', b'', b'SMEG+ 5.43.A.R2', os.urandom(4096)]
    ok = ko = 0

    def check(label, got, exp):
        nonlocal ok, ko
        good = got == exp
        ok += good
        ko += not good
        print('  %-48s emu=0x%08x ref=0x%08x  %s' % (label, got, exp, 'OK' if good else 'ECHEC'))

    for data in samples:
        p = emu.alloc_bytes(data)
        n = len(data)
        lab = repr(data) if n <= 16 else '<%d octets aleatoires>' % n
        print('donnee : ' + lab)
        # zlib embarque (C, extern "C")
        check('crc32(0, buf, len)            @019d7bd8',
              emu.call('crc32', [0, p, n]), zlib.crc32(data))
        check('adler32(1, buf, len)          @019d7650',
              emu.call('adler32', [1, p, n]), zlib.adler32(data))
        # methodes C++ CPatchManager (this = objet factice dans le tas)
        this = emu.alloc(16)
        check('CPatchManager::CRC32(this,buf,len,~0)',
              emu.call('_ZN13CPatchManager5CRC32EPhij', [this, p, n, 0xFFFFFFFF]),
              zlib.crc32(data))
        check('CPatchManager::CRC16(this,buf,len,0) [ARC]',
              emu.call('_ZN13CPatchManager5CRC16EPhit', [this, p, n, 0]), crc16_ref(data, 0))
        # CRC(this,buf,len) : this->+4 == 1 -> CRC32, sinon CRC16/MODBUS
        emu.write(this + 4, struct.pack('>I', 1))
        check('CPatchManager::CRC  (type=1 -> CRC32)',
              emu.call('_ZN13CPatchManager3CRCEPhi', [this, p, n]), zlib.crc32(data))
        emu.write(this + 4, struct.pack('>I', 0))
        check('CPatchManager::CRC  (type=0 -> CRC16/MODBUS)',
              emu.call('_ZN13CPatchManager3CRCEPhi', [this, p, n]), crc16_ref(data, 0xFFFF))

    # appel traversant le noyau vxWorks : mallocAligned -> auMalloc -> malloc (stub Python)
    print('appel avec import vxWorks intercepte :')
    emu.verbose = True
    r = emu.call('mallocAligned', [100, 16])
    print('  mallocAligned(100, 16) = 0x%08x  aligne 16 : %s' % (r, 'OK' if r % 16 == 0 else 'ECHEC'))
    ok += r % 16 == 0
    ko += r % 16 != 0
    print('\nbilan : %d OK, %d ECHEC' % (ok, ko))
    return 0 if ko == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
