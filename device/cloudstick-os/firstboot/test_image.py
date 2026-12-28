"""Image-specific copy must not represent preferences as commissioned storage."""
import unittest
from unittest.mock import patch

import graphical
import wizard


class ImageWizardTests(unittest.TestCase):
    def test_preparation_guidance(self):
        with patch.object(graphical, 'needs_card_setup', return_value=True):
            state = wizard.initial()
            for step, required in [('welcome', 'prepare this card'), ('wifi', 'Card preparation'),
                                   ('ready', 'Shut down the Pi safely')]:
                state['step'] = step
                page = graphical.render(state, '/fixture', False)
                self.assertIn(required, page)
                self.assertNotIn('starts automatically', page)

    def test_prepared_card_keeps_sign_in_path(self):
        state = wizard.initial()
        state['step'] = 'ready'
        with patch.object(graphical, 'needs_card_setup', return_value=False):
            page = graphical.render(state, '/fixture', False)
            self.assertIn('Open Account setup', page)
