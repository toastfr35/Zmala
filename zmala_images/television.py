"""Pin the tested soloHD runtime at acquisition and check it again offline."""
import hashlib
import io
import re
from urllib.request import urlopen
from zipfile import ZipFile

from zmala_system import host_storage

MEDIA = 'zmala_terminal/linux/tv_media.py'
FIRMWARE = 'dvb-demod-si2168-d60-01.fw'
WHEEL = 'av-16.1.0-cp313-cp313-manylinux_2_28_aarch64.whl'
USB = 'tv-runtime/recording-uuid'
PINS = {
    FIRMWARE: ('https://raw.githubusercontent.com/LibreELEC/dvb-firmware/master/firmware/'+FIRMWARE,
               '5e1c860e95a8d92b2716b0075dd00e55f99c2c368e35340f6b527c366ff27ee7'),
    WHEEL: ('https://files.pythonhosted.org/packages/51/23/'
            '408806503e8d5d840975aad5699b153aaa21eb6de41ade75248a79b7a37f/'+WHEEL,
            '57f657f86652a160a8a01887aaab82282f9e629abf94c780bbdbb01595d6f0f7'),
}
WHEEL_SIZE = 39215659
MODULES = ('dvb-core', 'em28xx', 'em28xx-dvb', 'si2157', 'si2168')


def checked(name, data):
    if hashlib.sha256(data).hexdigest() != PINS[name][1]:
        raise ValueError('Incorrect TV runtime digest: '+name)
    return data


def recording_uuid(value):
    if not re.fullmatch('[0-9A-F]{4}-[0-9A-F]{4}', value):
        raise ValueError('Expected a FAT volume UUID such as 1234-ABCD')
    return value


def retain(records, uuid=None, opener=urlopen):
    if uuid is not None:
        if MEDIA not in records:
            raise ValueError('USB recording requires a TV terminal')
        records[USB] = recording_uuid(uuid).encode(), False
    if MEDIA not in records:
        return
    for name, (url, _) in PINS.items():
        with opener(url, timeout=120) as response:
            data = response.read(WHEEL_SIZE+1)
        records['tv-runtime/'+name] = checked(name, data), False


def install(root, records, put):
    if MEDIA not in records:
        return 'ZMALA_DISPLAY_MODE=1280x720\n'
    firmware, wheel = (checked(name, records.get('tv-runtime/'+name, (b'',))[0])
                       for name in (FIRMWARE, WHEEL))
    put(root, 'usr/lib/firmware/'+FIRMWARE, firmware)
    install_wheel(root, wheel, put)
    settings = 'ZMALA_DISPLAY_MODE=1080p50\nZMALA_GPU_CAROUSEL=1\nZMALA_TV_DEBLOCK=1\n'
    if USB in records:
        install_mount(root, recording_uuid(records[USB][0].decode()), put)
        settings += 'ZMALA_TV_USB=1\n'
    return settings


def install_wheel(root, wheel, put):
    """Keep native libraries at their wheel-relative paths for the dynamic linker."""
    with ZipFile(io.BytesIO(wheel)) as archive:
        for item in archive.infolist():
            if not item.is_dir():
                put(root, 'usr/local/lib/python3.13/dist-packages/'+item.filename, archive.read(item))


def install_mount(root, uuid, put):
    # The deployed root is read-only when the drive is inserted.
    host_storage.safe(root, 'mnt/zmalausb').mkdir(mode=0o755, parents=True, exist_ok=True)
    device = 'dev-disk-by\\x2duuid-'+uuid.replace('-', '\\x2d')+'.device'
    unit = 'mnt-zmalausb.mount'
    put(root, 'etc/sudoers.d/zmalacall-recording-mount',
        'zmalaterminal ALL=(root) NOPASSWD: /usr/bin/systemctl start mnt-zmalausb.mount\n', 0o440)
    put(root, 'etc/systemd/system/'+unit,
        f'[Unit]\nDescription=Zmala recording drive\nJobTimeoutSec=4s\nBindsTo={device}\nAfter={device}\n'
        f'[Mount]\nWhat=/dev/disk/by-uuid/{uuid}\nWhere=/mnt/zmalausb\nType=vfat\n'
        'Options=rw,nosuid,nodev,noexec,uid=1000,gid=1000,fmask=0177,dmask=0077,flush\n')
    put(root, 'etc/udev/rules.d/99-zmala-recordings.rules',
        f'ACTION=="add", SUBSYSTEM=="block", ENV{{ID_FS_UUID}}=="{uuid}", '
        f'TAG+="systemd", ENV{{SYSTEMD_WANTS}}+="{unit}"\n')


def check_modules(directory):
    installed = {path.name.split('.')[0] for path in directory.rglob('*.ko*') if path.is_file()}
    missing = sorted(set(MODULES)-installed)
    if missing:
        raise ValueError('Missing soloHD modules: '+', '.join(missing))
