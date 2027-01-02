"""Offline recipe checks. Never install packages or write into the checkout."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dev22', ROOT / 'tools/build_dev22.py')
recipe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipe)


class PackageRecipe(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()

    def test_pinned_inputs_and_six_distinct_packages(self):
        recipe.checked(recipe.RECIPE / 'kit.patch', recipe.PATCH)
        recipe.checked(recipe.RECIPE / 'restore-progress.patch', recipe.PROGRESS_PATCH)
        listing = recipe.checked(recipe.RECIPE / 'SHA256SUMS', recipe.SUMS)
        names = [row.split('  ')[1] for row in listing.decode('ascii').splitlines()]
        self.assertEqual(len(names), 6)
        self.assertEqual(len(set(names)), 6)
        for name in names:
            self.assertEqual(name, Path(name).name)
            self.assertTrue(name.endswith('.deb'))

    def test_progress_release_changes_only_the_desktop(self):
        legacy_patch, legacy = recipe.desktop_recipe('dev22')
        current_patch, current = recipe.desktop_recipe('dev22.1')
        self.assertNotEqual(legacy_patch, current_patch)
        old, new = set(legacy.splitlines()), set(current.splitlines())
        self.assertEqual((len(old), len(new), len(old & new)), (6, 6, 5))
        self.assertEqual((old - new).pop().split()[1], b'cloudstick-first-setup_0.7.0~rc42.16~dev22_arm64.deb')
        self.assertEqual((new - old).pop().split()[1], b'cloudstick-first-setup_0.7.0~rc42.16~dev22.1_arm64.deb')

    def test_website_release_pairs_desktop_helper_and_link(self):
        _, previous = recipe.desktop_recipe('dev22.1')
        _, current = recipe.desktop_recipe('dev23')
        old, new = set(previous.splitlines()), set(current.splitlines())
        self.assertEqual((len(old), len(new), len(old & new)), (6, 6, 3))
        self.assertEqual({line.split()[1] for line in new - old}, {
            b'cloudstick-first-setup_0.7.0~rc42.16~dev23_arm64.deb',
            b'cloudstick-installer_0.7.1~rc42.16~dev23_all.deb',
            b'CloudStick-Link-dev20.14_all.deb',
        })

    def test_website_release_rejects_historical_desktop_inputs(self):
        with patch.object(recipe, 'NAME_RECIPE', self.tmp):
            (self.tmp / 'website.patch').write_bytes(recipe.desktop_recipe('dev22.1')[0])
            with self.assertRaisesRegex(ValueError, 'Unexpected contents'):
                recipe.desktop_recipe('dev23')

    def test_reporting_kit_pairs_site_guardian_and_updater(self):
        _, old = recipe.desktop_recipe('dev23')
        _, current = recipe.desktop_recipe('dev24')
        common = set(old.splitlines()) & set(current.splitlines())
        self.assertEqual(len(current.splitlines()), 6)
        self.assertEqual(len(common), 1)
        self.assertIn(b'cloudstick-wifi-recovery_', common.pop())
        self.assertEqual({line.split()[1] for line in current.splitlines()}, {
            b'CloudStick-Link-dev20.17_all.deb',
            b'cloudstick-first-setup_0.7.0~rc42.16~dev24_arm64.deb',
            b'cloudstick-installer_0.6.0+candidate3.fresh16_all.deb',
            b'cloudstick-installer_0.7.1~rc42.16~dev24_all.deb',
            b'cloudstick-updater_0.7.1~rc42.16~dev20.9_arm64.deb',
            b'cloudstick-wifi-recovery_0.7.1~rc42.16~dev21_arm64.deb',
        })

    def test_reporting_kit_refuses_swapped_recipe_or_inventory(self):
        for name in ('reporting.patch', 'SHA256SUMS'):
            expected = recipe.desktop_recipe('dev24')
            with self.subTest(name=name), patch.object(recipe, 'HEALTH_RECIPE', self.tmp):
                for path, data in zip(('reporting.patch', 'SHA256SUMS'), expected, strict=True):
                    (self.tmp / path).write_bytes(data if path != name else b'changed')
                with self.assertRaisesRegex(ValueError, 'Unexpected contents'):
                    recipe.desktop_recipe('dev24')

    def test_unknown_desktop_stops_before_build(self):
        with patch.object(recipe.os, 'geteuid', return_value=1000), self.assertRaisesRegex(ValueError, 'Unknown desktop'):
            recipe.build(self.tmp / 'unused', 'dev22.2')
        self.assertFalse((self.tmp / 'unused').exists())

    def test_swapped_release_inputs_stop_before_creating_output(self):
        for name in ('desktop.patch', 'SHA256SUMS'):
            with self.subTest(name=name), patch.object(recipe, 'PROGRESS_RECIPE', self.tmp):
                (self.tmp / 'desktop.patch').write_bytes(recipe.checked(
                    recipe.RECIPE.parent / 'dev22.1/desktop.patch', recipe.DESKTOP_PATCH))
                (self.tmp / name).write_bytes((recipe.RECIPE / (
                    'restore-progress.patch' if name == 'desktop.patch' else 'SHA256SUMS')).read_bytes())
                with (patch.object(recipe.os, 'geteuid', return_value=1000),
                      self.assertRaisesRegex(ValueError, 'Unexpected contents')):
                    recipe.build(self.tmp / 'unused', 'dev22.1')
                self.assertFalse((self.tmp / 'unused').exists())

    def test_website_restore_is_pinned_for_both_releases(self):
        data = recipe.checked(recipe.WEBSITE_RESTORE, recipe.WEBSITE_PATCH)
        damaged = self.tmp / 'restore-website.patch'
        damaged.write_bytes(data + b'changed')
        for version in ('dev22', 'dev22.1'):
            with (self.subTest(version=version), patch.object(recipe, 'WEBSITE_RESTORE', damaged),
                  patch.object(recipe.os, 'geteuid', return_value=1000),
                  self.assertRaisesRegex(ValueError, 'Unexpected contents')):
                recipe.build(self.tmp / version, version)
            self.assertFalse((self.tmp / version).exists())

    def test_damaged_recipe_stops_before_creating_output(self):
        (self.tmp / 'kit.patch').write_text('changed')
        destination = self.tmp / 'unused'
        with (
            patch.object(recipe, 'RECIPE', self.tmp),
            patch.object(recipe.os, 'geteuid', return_value=1000),
            self.assertRaisesRegex(ValueError, 'Unexpected contents'),
        ):
            recipe.build(destination)
        self.assertFalse(destination.exists())

    def test_rejects_link_even_to_valid_input(self):
        link = self.tmp / 'kit.patch'
        link.symlink_to(recipe.RECIPE / 'kit.patch')
        with self.assertRaisesRegex(ValueError, 'regular file'):
            recipe.checked(link, recipe.PATCH)

    def test_previous_build_is_never_replaced(self):
        sentinel = self.tmp / 'keep'
        sentinel.write_text('original')
        with patch.object(recipe.os, 'geteuid', return_value=1000):
            with self.assertRaises(FileExistsError):
                recipe.build(self.tmp)
            for path in (Path('relative-output'), ROOT / 'unused'):
                with self.assertRaises(ValueError):
                    recipe.build(path)
        self.assertEqual(list(self.tmp.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_text(), 'original')
