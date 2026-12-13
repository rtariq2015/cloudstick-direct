import json
import tempfile
import unittest
import subprocess
from pathlib import Path
from unittest.mock import patch
from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_connection import Device, ConnectionBlocked
from test_device_registry import synthetic_key
import service_control as control
import system_monitor as monitor


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        registry=Registry(Path(self.temp.name)/"registry")
        key=synthetic_key()
        registry.enroll("Test",Device("pi-test.local"),key,fingerprint(key))
        self.routes=ConnectionRoutes(registry)

    def restart(self, approved=True, mode="local"):
        return control.restart_website(self.routes,"Test",mode=mode,approved=approved)

    def test_correct_service_inventory(self):
        self.assertIn(control.WEBSITE,monitor.UNITS)
        self.assertIn("cloudstick-filen-usb.service",monitor.UNITS)
        self.assertIn("cloudstick-direct-refresh.timer",monitor.UNITS)
        self.assertNotIn("cloudstick.service",monitor.UNITS)

    def test_storage_and_network_monitor_only(self):
        for unit in monitor.UNITS-{control.WEBSITE}:
            with self.assertRaises(ConnectionBlocked):
                control.validate_action(unit,"restart")

    def test_only_restart_supported(self):
        control.validate_action(control.WEBSITE,"restart")
        for action in ("stop","disable","enable","start","reboot"):
            with self.assertRaises(ConnectionBlocked):
                control.validate_action(control.WEBSITE,action)

    def test_explicit_approval(self):
        with patch("service_control.run_bounded_probe") as run:
            with self.assertRaises(ConnectionBlocked):
                self.restart(approved=False)
            run.assert_not_called()

    def test_explicit_route(self):
        with self.assertRaises(ConnectionBlocked):
            self.restart(mode="automatic")

    def test_verified_website_result(self):
        response={"status":"WEBSITE_RESTART_VERIFIED","restart_requested":True}
        with patch("service_control.run_bounded_probe",return_value=subprocess.CompletedProcess(
            [],0,json.dumps(response),"")) as run:
            self.assertEqual(self.restart(),response)
            args=run.call_args.args[0]
            self.assertIn("StrictHostKeyChecking=yes",args)
            self.assertIn("cloudstick-direct-ui.service",args[-1])
            self.assertIn("--no-ask-password",args[-1])
            # Inspect executable tokens, not comments or descriptive text.
            import ast
            import shlex
            source = shlex.split(args[-1])
            self.assertEqual(source[:4], ["/usr/bin/python3", "-I", "-B", "-c"])
            self.assertEqual(len(source), 5)
            tree = ast.parse(source[4])
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn("sudo", node.value)
            calls = [
                node for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr == "run"
            ]
            self.assertEqual(len(calls), 1)
            argv = calls[0].args[0]
            self.assertIsInstance(argv, ast.List)
            self.assertEqual(argv.elts[0].value, "/usr/bin/systemctl")
            self.assertEqual(len(argv.elts), 2)
            self.assertIsInstance(argv.elts[1], ast.Starred)
            self.assertEqual(argv.elts[1].value.id, "args")
            self.assertEqual(run.call_args.kwargs["output_limit"], 2048)

    def test_approved_manager_context_and_agent_are_required_without_fallback(self):
        context = control.identity_context(self.routes.registry, self.routes, "Test", "local")
        with patch("service_control.run_bounded_probe") as run:
            with self.assertRaises(ConnectionBlocked):
                control.restart_website(self.routes, "Test", mode="local", approved=True, context=context)
            with self.assertRaises(ConnectionBlocked):
                control.restart_website(self.routes, "Test", mode="local", approved=True,
                                        context=(*context[:-1], "changed.invalid"), agent="/synthetic-agent")
            run.assert_not_called()
            run.return_value = subprocess.CompletedProcess(
                [], 0, '{"status":"WEBSITE_RESTART_VERIFIED","restart_requested":true}', "")
            result = control.restart_website(self.routes, "Test", mode="local", approved=True,
                                             context=context, agent="/synthetic-agent")
            self.assertEqual(result["status"], "WEBSITE_RESTART_VERIFIED")
            self.assertIn("IdentityAgent=/synthetic-agent", run.call_args.args[0])
            self.assertIn("IdentityFile=none", run.call_args.args[0])

    def test_permission_failure_not_retried(self):
        response={"status":"RESTART_NOT_CONFIRMED","restart_requested":True}
        with patch("service_control.run_bounded_probe",return_value=subprocess.CompletedProcess(
            [],0,json.dumps(response),"")) as run:
            self.assertEqual(self.restart(),response)
            run.assert_called_once()

    def test_disconnect_ambiguous_no_retry(self):
        with patch("service_control.run_bounded_probe",side_effect=subprocess.TimeoutExpired(
            "ssh",210)) as run:
            self.assertEqual(self.restart()["status"],"RESTART_OUTCOME_UNKNOWN")
            run.assert_called_once()

    def test_invalid_remote_result(self):
        with patch("service_control.run_bounded_probe",return_value=subprocess.CompletedProcess(
            [],0,'{"status":"WEBSITE_RESTART_VERIFIED","restart_requested":false}',"")):
            self.assertEqual(self.restart()["status"],"RESTART_OUTCOME_UNKNOWN")

    def test_absent_service_not_healthy(self):
        namespace={}
        # Load the actual service probe definitions without running the
        # full resource sampling code.
        exec(compile(monitor.PROBE.split("total_ram, available_ram = memory()")[0],
                     "monitor-definitions","exec"),namespace)
        for load,expected in (("not-found","not-installed"),("masked","masked"),("","unknown")):
            namespace["command"]=lambda args: load
            self.assertEqual(namespace["service_status"](control.WEBSITE),expected)


if __name__=="__main__":
    unittest.main(verbosity=2)
