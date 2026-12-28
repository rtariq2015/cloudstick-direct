"""Build coherent public metadata from a verified clean-source Debian artifact.

No installation, credential access, network, tag, push or release creation.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import verify_deb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'installer/agent'))
from product_release import CORE, DESKTOP_RUNTIME, validate_product, github_asset_name
from release_auth import canonical


def prepare(package, destination, *, qt_python=None):
    info = json.loads((ROOT/'installer/product.json').read_bytes())
    if info.get('channel') == 'local':
        raise ValueError('This card kit uses tools/build_candidate.py. Legacy Manager publication is disabled.')
    verify_deb.require(set(info)=={'schema','product','version','debian_version','channel','desktop_runtime'}
                       and info['schema']==1 and info['product']=='CloudStick Direct'
                       and info['desktop_runtime']==DESKTOP_RUNTIME,'Invalid product source identity')
    verify_deb.require(not verify_deb.command('git','-C',str(ROOT),'status','--porcelain'),
                       'Commit reviewed source/report changes before preparing a public release')
    version=info['debian_version']
    verify_deb.require(package.name=='cloudstick-installer_'+version+'_all.deb','Canonical manager filename required')
    verify_deb.verify(package,version,qt_python)
    release={'schema':1,'product':'cloudstick-installer','architecture':'all','version':version,
             'source_commit':verify_deb.command('git','-C',str(ROOT),'rev-parse','HEAD'),
             'filename':package.name,'size':package.stat().st_size,'sha256':verify_deb.digest(package)}
    desktop = package.with_name('cloudstick-installer_' + version + '_amd64.deb')
    verify_deb.verify(desktop, version, qt_python, desktop=True)
    desktop_release = dict(release, architecture='amd64', filename=desktop.name,
                           size=desktop.stat().st_size, sha256=verify_deb.digest(desktop))
    product={'schema':1,'product':'CloudStick Direct','version':info['version'],'channel':info['channel'],
             'desktop_runtime':DESKTOP_RUNTIME,'manager':release,
             'pi_core':{'release_id':478336470,'manifest':CORE},
             'account_runtime':{'component':'manager','install_after':'pi_core_commissioned',
                                'version':version,'sha256':release['sha256']}}
    raw=canonical(product)
    validate_product(raw)
    validate_product(canonical(dict(product, schema=2, desktop=desktop_release)))
    core=ROOT/'tests/fixtures'/CORE['filename']
    verify_deb.require(core.is_file() and core.stat().st_size==CORE['size']
                       and verify_deb.digest(core)==CORE['sha256'],'Original core artifact changed')
    destination.mkdir(mode=0o700)
    artifacts={github_asset_name(package.name):package.read_bytes(),CORE['filename']:core.read_bytes(),
               github_asset_name(desktop.name):desktop.read_bytes(),
               'desktop.manifest.json':canonical(desktop_release),
               'product.manifest.json':raw,'manager.manifest.json':canonical(release),
               'core.manifest.json':canonical(CORE)}
    for name,data in artifacts.items():
        fd=os.open(destination/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o400)
        with os.fdopen(fd,'wb') as output:
            output.write(data);output.flush();os.fsync(output.fileno())
    sums=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in sorted(artifacts.items()))
    with (destination/'SHA256SUMS').open('x') as output:
        output.write(sums);output.flush();os.fsync(output.fileno())
    print('PASS: coherent '+info['version']+' release assets; original core unchanged; no publication or installation')
    return product


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('package',type=Path)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--qt-python')
    args=parser.parse_args()
    prepare(args.package.absolute(),args.output_dir.absolute(),qt_python=args.qt_python)


if __name__=='__main__':main()
