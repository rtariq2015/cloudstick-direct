#!/usr/bin/env python3
"""Reconstruct a private candidate from a verified receipt. Never activate it."""
import argparse, hashlib, json, os, re, runpy, stat, shutil, sys, uuid
from pathlib import Path
ROOT=Path('/opt/cloudstick-storage')
RELEASE=ROOT/'restore-release-v1'
STATE=Path('/var/lib/cloudstick-storage')
BACKUPS=Path('/var/backups/cloudstick/verified-backups')
CAPACITY=16*1024**3
SIZES=tuple(n*1024**3 for n in (8,16,24,32))
RESERVE=10*1024**3+256*1024**2

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def protected(p, directory=False, private=False):
    s=p.lstat()
    need(p.resolve()==p and s.st_uid==0 and not s.st_mode&0o022 and (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1), 'Unsafe path: '+str(p))
    if private: need(not s.st_mode&0o077,'Not private: '+str(p))
    return s

def validate_receipt(r, op, size):
    need(re.fullmatch('[0-9a-f]{32}',op) is not None,'Invalid backup ID')
    need(r.get('operation_id')==op and r.get('result')=='BACKUP_VERIFIED' and r.get('type')=='file-level' and r.get('archive')=='backup.verified.zip','Invalid backup receipt')
    need(type(r.get('source_capacity_bytes')) is int and r['source_capacity_bytes'] in SIZES,'Unsupported backup size')
    need(type(r.get('archive_bytes')) is int and r['archive_bytes']==size and size>0,'Archive size mismatch')
    need(isinstance(r.get('archive_sha256'),str) and re.fullmatch('[0-9a-f]{64}',r['archive_sha256']) is not None,'Invalid digest')
    return r['archive_sha256']

def check_pins():
    for p in (ROOT, RELEASE, ROOT/'backup-release-v1'): protected(p,True)
    p=RELEASE/'pins.json'; protected(p)
    pins=json.loads(p.read_text())
    for name,sha in pins.items():
        f=ROOT/name; protected(f)
        need(hashlib.sha256(f.read_bytes()).hexdigest()==sha,'Installed source differs: '+name)
    for name in ('candidate_core.py','restore_candidate.py'): protected(RELEASE/name)

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['audit','prepare'])
    p.add_argument('backup_id',nargs='?')
    a=p.parse_args()
    need(os.geteuid()==0,'Root required')
    check_pins()
    for f in (STATE, STATE/'operations', BACKUPS): protected(f,True,True)
    c=runpy.run_path(str(ROOT/'coordinator.py')); c['verify_components']()
    with c['operation_lock'](STATE):
        c['require_idle'](STATE)
        free=shutil.disk_usage(STATE).free
        need(STATE.stat().st_dev==Path('/').stat().st_dev,'Unexpected candidate filesystem')
        if a.action=='audit':
            print(json.dumps(dict(supported_capacity_bytes=SIZES,available_bytes=free,required_bytes_by_gib={n//1024**3:n+RESERVE for n in SIZES},backup_count=len(list(BACKUPS.glob('*/receipt.json'))),activation_enabled=False),indent=2));return
        m=runpy.run_path(str(ROOT/'CloudStick_Storage_Stage09.py'))
        m['physical_console']()
        need(input('Type PREPARE-RESTORE-CANDIDATE to authorize: ').strip()=='PREPARE-RESTORE-CANDIDATE','Authorization missing')
        need(re.fullmatch('[0-9a-f]{32}',a.backup_id or '') is not None,'Backup ID required')
        folder=BACKUPS/a.backup_id; protected(folder,True,True)
        receipt=folder/'receipt.json'; archive=folder/'backup.verified.zip'
        need(protected(receipt,private=True).st_size<=65536,'Oversized receipt')
        size=protected(archive,private=True).st_size
        record=json.loads(receipt.read_text())
        sha=validate_receipt(record,a.backup_id,size)
        capacity=record['source_capacity_bytes']
        need(shutil.disk_usage(STATE).free>=capacity+RESERVE,'Insufficient space and reserve')
        core=runpy.run_path(str(ROOT/'storage_core.py'))
        need(core['digest'](archive)==sha,'Archive checksum mismatch')
        work=STATE/'operations'/('candidate-'+uuid.uuid4().hex);work.mkdir(mode=0o700);core['sync_dir'](work.parent)
        # Retain incomplete candidate on failure. Never remove a possibly mounted image.
        core['journal'](work,'PREPARING',backup_id=a.backup_id,activation_enabled=False)
        restore=work/'restore';restore.mkdir(mode=0o700)
        mod=runpy.run_path(str(RELEASE/'candidate_core.py'))
        mod['reconstruct'].__globals__['CORE']=core
        print('Preparing private candidate:',work,flush=True)
        result=mod['reconstruct'](archive,restore,sha,capacity)
        core['journal'](work,'RESTORE_VERIFIED',backup_id=a.backup_id,archive_sha256=sha,result=result,activation_enabled=False)
        print(json.dumps(dict(result,candidate=str(restore/'restored.verified.img'),activation_enabled=False),indent=2))

if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as exc:
        print('STOP:',exc,file=sys.stderr);sys.exit(1)
