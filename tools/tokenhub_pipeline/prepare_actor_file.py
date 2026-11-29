"""Unpack a cloud OBJ bundle or convert a cloud FBX to a local inspection GLB."""
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import zipfile


def unpack_obj(source, temp):
    generated = []
    target = source.with_name(source.stem + '_obj')
    with zipfile.ZipFile(source) as archive:
        for info in archive.infolist():
            name = PurePosixPath(info.filename)
            if name.is_absolute() or '..' in name.parts or '\\' in info.filename:
                raise ValueError('Invalid archive path')
            if info.is_dir():
                continue
            local = temp / name
            local.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, local.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            generated.append(name)
    if not any(name.suffix.lower() == '.obj' for name in generated):
        raise ValueError('Cloud OBJ archive contains no OBJ')
    for name in generated:
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        (temp / name).replace(output)
    return [str(target / name) for name in generated]


def convert_fbx(source, temp):
    engine = (os.environ.get('GODOT_BIN') or shutil.which('godot')
              or '/Applications/Godot.app/Contents/MacOS/Godot')
    if not Path(engine).is_file():
        raise FileNotFoundError(f'Godot executable not found: {engine}')
    dest = temp / (source.stem + '.glb')
    (temp / 'project.godot').write_text('config_version=5\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    env = dict(os.environ, HOME=str(temp), TMPDIR=str(temp), XDG_DATA_HOME=str(temp),
               XDG_CACHE_HOME=str(temp), XDG_CONFIG_HOME=str(temp))
    script = Path(__file__).resolve().with_name('export_rig.gd')
    subprocess.run([engine, '--headless', '--path', str(temp), '--log-file', str(temp / 'convert.log'),
                    '--script', str(script), '--', str(source), str(dest)],
                   cwd=temp, env=env, stdout=sys.stderr, check=True)
    output = source.with_suffix('.glb')
    dest.replace(output)
    return [str(output)]


if __name__ == '__main__':
    source = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=source.parent) as work:
        handlers = {'.zip': unpack_obj, '.fbx': convert_fbx}
        print(json.dumps(handlers[source.suffix.lower()](source, Path(work))))
