"""Retain and verify Astrid's ARM64 dependencies for offline installation."""
import hashlib
from urllib.request import urlopen

from .television import install_wheel

SESSION = 'zmala_terminal/astrid/session.py'
ABI = 'cp313-cp313-manylinux_2_17_aarch64.manylinux2014_aarch64.whl'
WHEELS = {
    'astrid-runtime/scipy-1.15.3-'+ABI: (
        'a2/66/a9618b6a435a0f0c0b8a6d0a2efb32d4ec5a85f023c2b79d39512040355b',
        35174018, '79167bba085c31f38603e11a267d862957cbb3ce018d8b38f79ac043bc92d825'),
    'astrid-runtime/websockets-15.0.1-'+ABI: (
        '31/1d/063b25dcc01faa8fada1469bdf769de3768b7044eac9d41f734fd7b6ad6d',
        183111, '595b6c3969023ecf9041b2936ac3827e4623bfa3ccf007575f04c5a6aa318c22'),
}


def verify(name, data):
    _, size, digest = WHEELS[name]
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Missing or incorrect Astrid dependency: '+name)


def retain(records, opener=urlopen):
    if SESSION not in records:
        return
    for name, (path, size, _) in WHEELS.items():
        url = 'https://files.pythonhosted.org/packages/'+path+'/'+name.split('/')[-1]
        with opener(url, timeout=120) as response:
            data = response.read(size+1)
        verify(name, data)
        records[name] = data, False


def install(root, records, put):
    if SESSION not in records:
        return
    for name in WHEELS:
        verify(name, records.get(name, (b'',))[0])
    for name in WHEELS:
        install_wheel(root, records[name][0], put)
