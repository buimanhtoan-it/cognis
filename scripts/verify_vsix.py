"""Verify the actual release archive and version lockstep (Python 3.11+, no deps)."""
import argparse
import json
from pathlib import Path
import tomllib
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / 'apps' / 'cognis-mcp'


def verify(archive: Path, tag: str | None) -> None:
    version = tomllib.loads((ROOT / 'Cargo.toml').read_text(encoding='utf-8'))['workspace']['package']['version']
    package = json.loads((EXT / 'package.json').read_bytes())
    lock = json.loads((EXT / 'package-lock.json').read_bytes())
    if any(v != version for v in (package['version'], lock['version'], lock['packages']['']['version'])):
        raise ValueError('Cargo, extension and npm lockfile versions disagree')
    if tag is not None and tag != f'v{version}':
        raise ValueError(f'{tag} does not match v{version}')
    if archive.name != f'cognis-mcp-{version}.vsix':
        raise ValueError(f'unexpected VSIX filename: {archive.name}')

    with ZipFile(archive) as z:
        names = z.namelist()
        allowed = {'[Content_Types].xml', 'extension.vsixmanifest', 'extension/package.json',
                   'extension/readme.md', 'extension/LICENSE.txt', 'extension/out/LICENSE'}
        allowed.update('extension/media/' + p.name for p in (EXT / 'media').glob('*.png'))
        allowed.update('extension/out/' + p.stem + '.js' for p in (EXT / 'src').glob('*.ts'))
        if set(names) != allowed or len(names) != len(allowed):
            raise ValueError(f'unexpected, missing or duplicate VSIX entries: {set(names) ^ allowed}')
        manifest = json.loads(z.read('extension/package.json'))
        ident = ElementTree.fromstring(z.read('extension.vsixmanifest')).find('.//{*}Identity')
        if (manifest['version'], manifest['name'], manifest['publisher'], manifest['main']) != (
                version, 'cognis-mcp', 'ToanBui', './out/extension.js'):
            raise ValueError('wrong packaged extension identity or entrypoint')
        if ident is None or (ident.get('Version'), ident.get('Publisher'), ident.get('Id')) != (
                version, manifest['publisher'], manifest['name']):
            raise ValueError('VSIX XML identity does not match the extension manifest')
        if z.testzip() or z.read('extension/out/LICENSE') != (ROOT / 'LICENSE').read_bytes():
            raise ValueError('corrupt archive or incomplete Apache license')
        print(f'OK: {manifest["publisher"]}.{manifest["name"]}@{version}, {len(names)} verified entries')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--tag', help='expected Git tag, e.g. v0.1.1')
    args = parser.parse_args()
    verify(args.archive, args.tag)
