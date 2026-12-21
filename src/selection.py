"""A fixed-size GRUB environment block, compatible with grub-editenv."""
from pathlib import Path
import os
import stat

from catalog import image_identity

HEADER = b'# GRUB Environment Block\n'
SIZE = 1024


def environment(path=''):
    if path and (not path.startswith('/iso/') or any(c in path for c in '\r\n\x00')
                 or '..' in Path(path).parts or not path.lower().endswith('.iso')):
        raise ValueError('Недопустимый путь ISO')
    data = HEADER + (('flashos_next=' + path + '\n').encode('utf-8') if path else b'')
    if len(data) > SIZE:
        raise ValueError('Слишком длинный путь ISO')
    return data.ljust(SIZE, b'#')


def write_environment(stream, path=''):
    """Complete raw writes without replacing GRUB's preallocated block."""
    pending = memoryview(environment(path))
    while pending:
        written = stream.write(pending)
        if not written:
            raise OSError('Не удалось сохранить одноразовую загрузку')
        pending = pending[written:]


def _environment_file(root, create_directory=False):
    directory = Path(root) / 'ventoy'
    if directory.is_symlink():
        raise ValueError('Недопустимая папка одноразовой загрузки')
    if create_directory:
        directory.mkdir(exist_ok=True)
    target = directory / 'flashos.env'
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError('Недопустимый файл одноразовой загрузки')
    return target


def initialize(root):
    """Reset the request after the caller has verified the USB state partition.

    This file is disposable state, so a lost or interrupted write must not
    prevent the live menu from starting. Keep healthy allocations in place.
    """
    target = _environment_file(root, create_directory=True)
    try:
        stream = target.open('r+b', buffering=0)
    except FileNotFoundError:
        stream = target.open('xb', buffering=0)
    with stream:
        write_environment(stream)
        stream.truncate(SIZE)
        os.fsync(stream.fileno())


def arm(root, image, state_root=None):
    root = Path(root).resolve()
    target = _environment_file(state_root or root)
    if not image.bootable or image.path.is_symlink():
        raise ValueError('Этот образ нельзя запустить')
    if '/' + image.path.resolve().relative_to(root).as_posix() != image.relative:
        raise ValueError('Путь образа изменился')
    info = image.path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size != image.size or
            (image.identity and image_identity(info) != image.identity)):
        raise ValueError('Образ изменился. Обновите список клавишей F5')
    # In-place update preserves the preallocated block GRUB can safely rewrite.
    with target.open('r+b', buffering=0) as stream:
        old = stream.read(SIZE + 1)
        if len(old) != SIZE or not old.startswith(HEADER):
            raise ValueError('Повреждён файл одноразовой загрузки')
        stream.seek(0)
        write_environment(stream, image.relative)
        os.fsync(stream.fileno())


def cancel(root):
    target = _environment_file(root)
    with target.open('r+b', buffering=0) as stream:
        if stream.read(len(HEADER)) != HEADER:
            raise ValueError('Повреждён файл одноразовой загрузки')
        stream.seek(0)
        write_environment(stream)
        stream.truncate(SIZE)
        os.fsync(stream.fileno())
