"""Run inside the isolated ARM guest, once per side of a real guest restart."""
import os
import socket
import sys
from pathlib import Path

DESKTOP = Path('/usr/share/cloudstick-first-setup')


def require(condition):
    if not condition:
        raise ValueError('Unexpected Link recovery result')


def offline(*args, **kwargs):
    raise OSError('No network in Link fixture')


def verify(stage):
    require(stage in ('before', 'after') and os.geteuid() != 0 and sys.flags.isolated)
    flag = 'isolated' if stage == 'before' else 'normal'
    require('cloudstickqa=' + flag in Path('/proc/cmdline').read_text().split())
    fixture = Path('/p41')
    home = Path.home() / '.qa-link-4215'
    if stage == 'before':
        home.mkdir(mode=0o700)
    require(home.is_dir() and not home.is_symlink() and home.stat().st_uid == os.geteuid())
    os.environ['HOME'] = str(home)
    socket.socket.connect = socket.create_connection = offline
    sys.path.insert(0, str(DESKTOP))
    import cloudstick_link as link
    import cloudstick_mcp as mcp
    import home_updates as updates
    import link_state as state
    import maintenance as jobs
    for module in (link, mcp, updates, state, jobs):
        require(Path(module.__file__).parent == DESKTOP)
    require(state.ROOT.parent == updates.STATE.parent == home)
    sys.path.append(str(fixture))
    import verify_repairs
    verify_repairs.verify(home / 'repair-fixture', stage)
    state.active = lambda: True
    grant = {'generation': 'local-test', 'enabled': True, 'digest': 'synthetic'}
    action = 'cloudstick_request_update_check'

    def call(name):
        return mcp.direct_call(grant, name)['result']['structuredContent']

    def stop_after_claim(key):
        require(key == action)
        with (home / 'called').open('x') as out:
            out.write('once')
        raise SystemExit(7)

    if stage == 'before':
        link.save(state.STATE, grant)
        require(call(action)['status'] == 'pending')
        jobs.perform = stop_after_claim
        try:
            jobs.decide(grant, jobs.current(grant), True)
        except SystemExit as exc:
            require(exc.code == 7)
        interrupted = jobs.current(grant)
        require(interrupted['status'] == 'interrupted')
        link.save(home / 'stale-review.json', interrupted)
        require(call(action)['status'] == 'busy')
        print('LINK_CLAIM_INTERRUPTED')
        return

    old = link.read(home / 'stale-review.json')
    current = jobs.current(grant)
    require(old['review_boot'] != current['review_boot'])
    require(old['request_id'] == current['request_id'] == call(jobs.STATUS)['request_id'])
    require(call(jobs.STATUS)['status'] == 'interrupted')
    require(call(action)['status'] == 'busy')
    try:
        jobs.acknowledge(grant, old)
    except ValueError:
        pass
    else:
        raise ValueError('Accepted a stale review')
    require(call(action)['status'] == 'busy')
    paused = state.change(grant, enabled=False)
    grant = state.change(paused, enabled=True)
    require(call(jobs.STATUS) == {'status': 'review_required'})
    require(call(action)['status'] == 'busy')
    state.revoke(grant)
    require(jobs.current(None)['request_id'] == old['request_id'])
    grant = dict(grant, generation='new-test', digest='other')
    link.save(state.STATE, grant)
    require(call(jobs.STATUS) == {'status': 'review_required'})
    require(call(action)['status'] == 'busy')
    try:
        jobs.acknowledge(grant, current)
    except ValueError:
        pass
    else:
        raise ValueError('Stale review crossed access change')
    jobs.acknowledge(grant, jobs.current(grant))
    require(call(jobs.STATUS)['status'] == 'idle')
    print('LINK_PAUSE_REVOKE_RECOVERY')
    require((home / 'called').read_text() == 'once')
    require(call(action)['status'] == 'pending')
    print('LINK_REBOOT_REVIEW_NO_REPLAY')
    updates.TRUST = fixture / 'qa-publisher.pub'
    updates.LOCAL = fixture / 'qa-release-2.json'

    def healthy(data, autostart, commit):
        commit()

    def fail_new(data, autostart, commit):
        if data['revision'] == 2:
            raise ValueError('Simulated startup failure')
        commit()

    def verify_result(revision, outcome, status):
        observed = []

        def check_live(data, auto, commit):
            commit()
            observed.append(updates.offer_report())
        require(updates.activate(False, check_live))
        require(updates.offer_report() == 'check_unconfirmed')
        report, = observed
        require(report == {'status': status, 'home_revision': revision, 'home_outcome': outcome})
        require(updates.load()['highest'] == 2 and updates.load()['pending'] is None)
        return updates.canonical(report)

    first = (fixture / 'qa-release-1.json').read_text()
    second = updates.LOCAL.read_text()
    updates.stage(first)
    require(updates.activate(False, healthy))
    updates.stage(second)
    require(updates.activate(False, fail_new))
    verify_result(1, 'failed', 'home_held')
    # Reset only the synthetic supervisor record for the independent success path.
    updates.save(updates.initial())
    for release in (first, second):
        updates.stage(release)
        require(updates.activate(False, healthy))
    verify_result(2, 'installed', 'home_current')
    updates.rollback()
    require(updates.activate(False, healthy))
    result = verify_result(1, 'restored', 'home_held')
    updates.bounded_process = lambda mode, seconds: result
    jobs.decide(grant, jobs.current(grant), True)
    report = call(jobs.STATUS)
    require(report['home_revision'] == 1 and report['home_outcome'] == 'restored')
    require(report['status'] == 'home_held')
    require(call(jobs.HISTORY)['events'][-1]['state'] == 'restored')
    require('Rolled back' in link.home_message(report))
    print('LINK_SIGNED_HOME_SUCCESS_FAILURE_ROLLBACK')

    updates.save(updates.initial())
    updates.stage(second)
    require(updates.activate(False, healthy))
    original = updates.STATE.read_bytes()
    from unittest.mock import patch

    def crash(data, auto, commit):
        commit()
        require(updates.offer_report()['status'] == 'home_current')
        raise ValueError('Synthetic late exit')

    with patch.object(updates, 'save', side_effect=OSError('Synthetic save error')) as save:
        require(not updates.activate(False, crash))
        require(save.call_count == 1 and save.call_args.args[0]['event'] == 'late')
    with updates.live_home(None):
        require(updates.offer_report() == 'check_unconfirmed')
        require(original == updates.STATE.read_bytes() and updates.load()['highest'] == 2)
    print('HOME_FALLBACK_SAVE_FAILURE_UNCONFIRMED')


if __name__ == '__main__':
    verify(sys.argv[1])
