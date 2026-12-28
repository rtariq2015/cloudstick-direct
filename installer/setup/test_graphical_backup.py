"""Disposable account fixtures. No account, network, actual service or installed state."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call

import account_setup
import filen_graphical as gui
import filen_prompts as prompts
import tailscale_activate as ts


def screen(kind):
    label = prompts.PROMPTS[kind].encode()
    return (b'\x1b[?2004h\x1b[?25l\x1b[38;5;10m?\x1b[39m ' + label + b'  \r\x1b['
            + str(len(label) + 3).encode() + b'C\x1b[?25h')


class PromptTests(unittest.TestCase):
    def run_chain(self, kinds):
        stream = [piece for kind in kinds for piece in (screen(kind)[:6], screen(kind)[6:])] + [b'']
        sent = []
        with (patch.object(prompts.select, 'select', side_effect=lambda *a: ([1] if a[-1] else [], [], [])),
              patch.object(prompts.os, 'read', side_effect=stream),
              patch.object(prompts.os, 'write', side_effect=lambda fd, data: sent.append(data) or len(data)),
              patch.object(prompts.termios, 'tcgetattr', return_value=[0] * 4)):
            prompts.converse(1, {'email': 'fixture@example.invalid', 'password': 'synthetic', 'mfa': '123456'}.get)
        return sent

    def test_sign_in_without_mfa(self):
        self.assertEqual(self.run_chain(['export', 'email', 'password', 'keep']),
                         [b'y\r', b'fixture@example.invalid\r', b'synthetic\r', b'n\r'])

    def test_sign_in_with_mfa(self):
        self.assertEqual(self.run_chain(['export', 'email', 'password', 'mfa', 'keep'])[-2:], [b'123456\r', b'n\r'])

    def test_wrong_password_stops_on_repeated_login(self):
        with self.assertRaisesRegex(gui.Stop, 'rejected'):
            self.run_chain(['export', 'email', 'password', 'email'])

    def test_unknown_prompt_and_out_of_order(self):
        for frame in (screen('password').replace(b'Password', b'Whatever'), screen('keep'),
                      screen('password') * 2, screen('password') + b'X'):
            with self.assertRaisesRegex(gui.Stop, 'prompt'):
                prompts.prompt_state(frame, 'email')

    def test_interrupt_not_success(self):
        with self.assertRaisesRegex(gui.Stop, 'network'):
            self.run_chain(['export', 'email', 'password'])

    def test_reject_control_input(self):
        with self.assertRaises(gui.Stop):
            prompts.answer('password', lambda _: 'invalid\ninput')


class TrustedServiceTests(unittest.TestCase):
    def test_trusted_runtime_states_and_replaced_unit(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            unit = Path(folder) / 'synthetic.service'
            content = gui.render_service('/Synthetic')
            unit.write_text(content)
            radio = unit.parent / (unit.name + '.d') / '90-radio.conf'
            radio.parent.mkdir()
            source = Path(__file__).resolve().parents[1] / 'guardian-r3/payload/etc/systemd/system'
            radio.write_bytes((source / 'cloudstick-filen-usb.service.d/90-radio.conf').read_bytes())

            def metadata(path):
                return SimpleNamespace(st_mode=0o100644, st_nlink=1, st_uid=0, st_size=path.stat().st_size)

            with (patch.object(gui.activation, 'UNIT_PATH', unit),
                  patch.object(gui.activation, 'check_root_directory'),
                  patch.object(Path, 'lstat', metadata),
                  patch.object(gui.activation, 'system_command') as show):
                for flag, active, state in [('enabled','failed','failed'), ('disabled','failed','failed-disabled'),
                                            ('enabled','activating','starting'), ('enabled','inactive','stopped')]:
                    show.return_value = (f'FragmentPath={unit}\nDropInPaths={radio}\nNeedDaemonReload=no\n'
                                         f'LoadState=loaded\nUnitFileState={flag}\nActiveState={active}')
                    self.assertEqual(gui.service(content), state)
                show.return_value = show.return_value.replace('DropInPaths=', 'DropInPaths=extra')
                with self.assertRaises(gui.Stop):
                    gui.service(content)
                unit.write_text('!' + content[1:])
                show.reset_mock()
                with self.assertRaises(gui.Stop):
                    gui.service(content)
                show.assert_not_called()


class JourneyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.dest = '/Synthetic'
        self.email = 'fixture@example.invalid'
        for key, value in [('STATE', self.folder), ('BINDING', self.folder / 'binding')]:
            self.enterContext(patch.object(gui, key, value))
        for key in ['require_context', 'service', 'probe', 'approve', 'send', 'claim']:
            setattr(self, key, self.enterContext(patch.object(gui, key)))
        self.probe.return_value = (self.email, self.dest)
        self.config = self.enterContext(patch.object(gui.activation, 'verified_service_configuration',
            return_value=(self.dest, gui.render_service(self.dest))))
        self.command = self.enterContext(patch.object(gui.activation, 'system_command'))
        self.activate = self.enterContext(patch.object(gui.activation, 'activate_filen_backup',
            side_effect=lambda **kw: kw['graphical_review'](self.dest)))

    def test_usb_guards_stop_before_service_or_cloud_and_send_only_fixed_reason(self):
        from account_events import event, parse
        for detached, source, reason in [(RuntimeError("private"), None, "usb-detach"),
                                         (None, OSError("private"), "usb-source")]:
            with (patch.object(gui.activation, "verify_usb_source", side_effect=source) as check,
                  patch.object(gui, "require_context") as context):
                def verify(detached=detached):
                    def detach():
                        if detached:
                            raise detached
                    gui.activation.verify_backup_storage({"detached": detach})

                context.side_effect = verify
                with self.assertRaises(SystemExit):
                    gui.setup(lambda: gui.check_backup(sample=True))
                self.assertEqual(check.call_count, int(detached is None))
                self.send.assert_called_with("account-error", reason)
                self.assertEqual(parse(event("account-error", reason)), ("account-error", reason))
                self.config.assert_not_called()
                self.probe.assert_not_called()

    def test_destination_plan_service_wire_and_existing_backup(self):
        from account_events import event, parse, LINE_LIMIT
        import sys
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'agent'), *sys.path]):
            from installation_plan import InstallationPlan, OperationBlocked
        from filen_service import validate_destination
        for depth in (5, 8):
            path = ('/' + 'x' * 64) * depth
            plan = InstallationPlan('a' * 64, enable_filen=True, filen_destination=path)
            self.assertEqual(validate_destination(plan.filen_destination), path)
            wire = event('filen-destination', path).replace(b'\n', b'\r\n')
            self.assertLessEqual(len(wire), LINE_LIMIT)
            self.assertEqual(parse(wire), ('filen-destination', path))
            self.config.return_value = (path, gui.render_service(path))
            self.service.return_value = 'paused'
            gui.check_backup()
            self.send.assert_any_call('filen-destination', path)
        for invalid in (path + 'x', path + '/x', '/a//b'):
            with self.assertRaises(OperationBlocked):
                InstallationPlan('a'*64, enable_filen=True, filen_destination=invalid)
            with self.assertRaises(ValueError):
                validate_destination(invalid)
            with self.assertRaises(ValueError):
                event('filen-destination', invalid)
        with self.assertRaises(ValueError):
            parse(wire + b' ' * LINE_LIMIT)
        self.command.assert_not_called()

    def test_invalid_saved_destination_stops_before_probe(self):
        from filen_service import InvalidDestination
        self.config.side_effect = InvalidDestination()
        with self.assertRaises(SystemExit):
            gui.setup()
        self.send.assert_called_once_with('account-error', 'destination')
        self.probe.assert_not_called()
        self.command.assert_not_called()

    def test_check_reports_observed_cloud_state_and_no_changes(self):
        self.service.return_value = 'paused'
        gui.check_backup()
        self.send.assert_has_calls([call('backup-state','paused'), call('filen-destination', self.dest),
                                    call('backup-result','cloud')])
        self.probe.side_effect = gui.Stop('expired')
        gui.check_backup()
        self.send.assert_called_with('backup-result', 'expired')
        self.command.assert_not_called()
        self.claim.assert_not_called()
        self.activate.assert_not_called()

    def test_usb_sample_remote_absent_mismatch_and_match(self):
        token = '1' * 32
        name, text = gui.sample_file(token)
        with self.assertRaisesRegex(gui.Stop, 'missing'):
            gui.compare_sample(token, self.dest, self.folder)
        (self.folder / name).write_text(text)
        row = dict(type='file', name=name, size=len(text))
        with patch.object(gui, 'native', side_effect=[[], [row], {'text':'different'}, [row], {'text':text}]) as cli:
            for outcome in ['waiting', 'mismatch']:
                with self.assertRaisesRegex(gui.Stop, outcome):
                    gui.compare_sample(token, self.dest, self.folder)
            gui.compare_sample(token, self.dest, self.folder)
            cli.assert_called_with(gui.AUTH_FILE, 'cat', self.dest + '/' + name)
        (self.folder / name).write_text('different')
        with self.assertRaisesRegex(gui.Stop, 'mismatch'):
            gui.compare_sample(token, self.dest, self.folder)

    def test_first_sign_in_separate_folder_and_upload_approval(self):
        self.service.side_effect = ['absent', 'absent', 'absent', 'running']
        self.probe.side_effect = [gui.Stop('new')] + [(self.email, self.dest)] * 5
        gui.journey()
        self.assertEqual(self.approve.call_args_list, [call('login', 'new'), call('review', 'enable')])
        self.assertEqual([x.args[0] for x in self.probe.call_args_list],
                         ['inspect', 'login', 'choose', 'create', 'empty', 'check'])
        self.send.assert_called_with('filen-result', 'running')

    def test_existing_account_interrupted_folder_check_never_recreates(self):
        (self.folder / 'filen-folder-attempt').touch()
        self.service.side_effect = ['absent', 'absent', 'running']
        gui.journey()
        self.claim.assert_not_called()
        self.assertEqual([x.args[0] for x in self.probe.call_args_list],
                         ['inspect', 'choose', 'empty', 'empty', 'check'])

    def test_pause_and_resume_do_not_reinstall(self):
        for before, after, verb in [('running','paused','disable'), ('paused','running','enable')]:
            self.service.side_effect = [before, before, after]
            gui.journey()
            self.command.assert_called_with('/usr/bin/systemctl', verb, '--now', gui.activation.UNIT)
            self.send.assert_called_with('filen-result', after)
        self.activate.assert_not_called()

    def test_failed_service_check_pause_renew_and_restart(self):
        gui.bind_account(self.email)
        for state in ('failed', 'failed-disabled', 'stopped'):
            self.service.return_value = state
            self.service.side_effect = None
            self.probe.side_effect = gui.Stop('expired')
            gui.check_backup()
            self.send.assert_any_call('backup-state', state)
            self.send.assert_called_with('backup-result', 'expired')
            self.service.side_effect = [state, state, 'failed-disabled', 'failed-disabled',
                                        'failed-disabled', 'paused', 'running']
            self.probe.side_effect = [gui.Stop('expired')] + [(self.email, self.dest)] * 4
            gui.journey()
            self.assertEqual(self.approve.call_args_list, [call('review','pause-repair'),
                             call('login','expired'), call('review','restart')])
            self.probe.assert_any_call('login', self.dest, gui.digest(self.email))
            self.assertEqual([c.args[1] for c in self.command.call_args_list], ['disable','reset-failed','enable'])
            self.send.assert_called_with('filen-result','running')
            self.command.reset_mock()
            self.approve.reset_mock()
        self.activate.assert_not_called()
        self.claim.assert_not_called()

    def test_repair_requires_consent_stable_state_and_verified_stop(self):
        gui.bind_account(self.email)
        self.service.return_value = 'failed'
        self.approve.side_effect = gui.Stop('timeout')
        with self.assertRaises(gui.Stop):
            gui.journey()
        self.approve.side_effect = None
        self.service.side_effect = ['failed','running']
        with self.assertRaisesRegex(gui.Stop, 'changed'):
            gui.journey()
        self.command.assert_not_called()
        self.service.side_effect = ['failed','failed','running']
        with self.assertRaisesRegex(gui.Stop, 'service'):
            gui.journey()
        self.probe.assert_not_called()
        self.assertEqual(gui.BINDING.read_text(), gui.digest(self.email))

    def test_repair_pause_offline_or_decline_restart(self):
        for outage in (True, False):
            self.service.side_effect = ['failed','failed','paused','paused']
            self.probe.side_effect = gui.Stop('network') if outage else None
            self.approve.side_effect = [None, gui.Stop('timeout')]
            if outage:
                gui.journey()
                self.send.assert_called_with('filen-result','paused')
            else:
                with self.assertRaises(gui.Stop):
                    gui.journey()
            self.command.assert_called_once_with('/usr/bin/systemctl','disable','--now',gui.activation.UNIT)
            self.command.reset_mock()

    def test_expired_active_sign_in_requires_pause_and_same_account(self):
        gui.bind_account(self.email)
        self.service.side_effect = ['running','running','paused','paused','paused','running']
        self.probe.side_effect = [gui.Stop('expired')] + [(self.email, self.dest)] * 4
        gui.journey()
        self.assertEqual(self.approve.call_args_list,
            [call('review','pause-expired'), call('login','expired'), call('review','resume')])
        self.assertIn(call('login', self.dest, gui.digest(self.email)), self.probe.call_args_list)

    def test_local_running_report_precedes_cloud_failure(self):
        self.service.side_effect = ['absent', 'absent', 'running']
        self.probe.side_effect = [(self.email, self.dest)] * 4 + [gui.Stop('network')]
        with self.assertRaises(SystemExit):
            gui.setup()
        self.assertEqual(self.send.call_args_list[-2:],
                         [call('filen-running', 'checked'), call('account-error', 'network')])

    def test_running_service_can_pause_during_outage(self):
        self.service.side_effect = ['running', 'running', 'paused']
        self.probe.side_effect = gui.Stop('network')
        gui.journey()
        self.approve.assert_called_once_with('review', 'pause-offline')
        self.command.assert_called_once_with('/usr/bin/systemctl', 'disable', '--now', gui.activation.UNIT)
        self.assertEqual(self.probe.call_count, 1)
        self.send.assert_called_with('filen-result', 'paused')

    def test_unbound_expired_account_protected(self):
        self.service.return_value = 'paused'
        self.probe.side_effect = gui.Stop('expired')
        with self.assertRaisesRegex(gui.Stop, 'profile'):
            gui.journey()
        self.command.assert_not_called()
        self.approve.assert_not_called()

    def test_outage_not_a_new_sign_in(self):
        self.probe.side_effect = gui.Stop('network')
        with self.assertRaisesRegex(gui.Stop, 'network'):
            gui.journey()
        self.approve.assert_not_called()

    def test_missing_usb_no_profile_access(self):
        self.require_context.side_effect = ValueError
        with self.assertRaises(ValueError):
            gui.journey()
        self.probe.assert_not_called()

    def test_cancel_preserves_profile_and_unit(self):
        self.service.return_value = 'running'
        self.approve.side_effect = gui.Stop('timeout')
        with self.assertRaises(gui.Stop):
            gui.journey()
        self.command.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_saved_history_survives_renewal(self):
        auth = self.folder / 'saved'
        auth.write_bytes(b'prior')
        history = self.folder / 'history'
        history.write_bytes(b'unchanged')

        def export(path, ask):
            ask('email')
            path.write_bytes(b'replacement')

        with (patch.object(gui, 'AUTH_FILE', auth), patch.object(gui, 'export', export),
              patch.object(gui, 'ask', return_value=self.email), patch.object(gui, 'folders'),
              patch.object(gui, 'verify_auth_file'),
              patch.object(gui, 'account', side_effect=[self.email, gui.Stop('expired')])):
            gui.login(gui.digest(self.email))
        self.assertEqual(auth.read_bytes(), b'replacement')
        self.assertEqual(next(self.folder.glob('previous-*')).read_bytes(), b'prior')
        self.assertEqual(history.read_bytes(), b'unchanged')


class RemoteTests(unittest.TestCase):
    def test_post_login_checks_device_again(self):
        with (patch.object(account_setup, 'connect_tailscale_graphically'),
              patch.object(ts, 'read_status', return_value={'BackendState':'Running','Self':{'Online':True}}),
              patch.object(account_setup, 'emit_event') as emit):
            account_setup.guided_private()
        emit.assert_called_once_with('private-verified', 'online')

    def test_rejected_or_pending_is_not_connected(self):
        for state, expected in [('NeedsMachineAuth','pending'), ('NeedsLogin','expired'), ('Stopped','offline')]:
            with (patch.object(ts, 'read_status', return_value={'BackendState':state}),
                  patch.object(account_setup, 'emit_event') as emit, self.assertRaises(account_setup.AccountSetupBlocked)):
                account_setup.verify_remote_access()
            emit.assert_called_once_with('account-error', expected)

    def test_existing_website_requires_matching_origin_route_and_challenge(self):
        origin = 'https://fixture.example.ts.net'
        with (patch.object(account_setup, 'require_context'),
              patch.object(ts, 'require_empty_routes', side_effect=ts.TailscaleActivationBlocked),
              patch.object(ts, 'read_status', return_value={'BackendState':'Running','Self':{'Online':True}}),
              patch.object(ts, 'verified_origin', return_value=origin),
              patch.object(ts, 'verify_installed_origin') as installed,
              patch.object(account_setup.subprocess, 'run') as route,
              patch.object(ts, 'verify_funnel_route') as verify,
              patch.object(ts, 'verify_protected_website') as challenge,
              patch.object(ts, 'activate_funnel') as activate,
              patch.object(account_setup, 'emit_event') as emit):
            route.return_value.stdout = b'{}'
            account_setup.guided_website()
        activate.assert_not_called()
        installed.assert_called_once_with(origin)
        verify.assert_called_once_with(origin, {})
        challenge.assert_called_once_with(origin)
        emit.assert_called_once_with('website-verified', origin)
