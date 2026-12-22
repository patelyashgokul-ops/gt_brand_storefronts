from odoo.exceptions import ValidationError
from .common import StorefrontCase


class TestAssignment(StorefrontCase):
    def test_20_bulk(self):
        wizard = self.wizard(self.p | self.q, self.brand)
        self.assertEqual((wizard.selected_count, wizard.assigned_count, wizard.change_count), (2, 0, 2))
        wizard.action_assign()
        wizard.action_assign()
        self.assertEqual((wizard.assigned_count, wizard.change_count), (2, 0))
        self.assertEqual(self.q.gt_storefront_brand_id, self.brand)

    def test_archived_selection(self):
        wizard = self.wizard(self.old | self.p, self.brand)
        self.assertEqual(wizard.selected_count, 2)
        wizard.action_assign()
        self.assertEqual(self.old.gt_storefront_brand_id, self.brand)

    def test_21_confirm(self):
        self.p.gt_storefront_brand_id = self.shared
        wizard = self.wizard(self.p, self.brand)
        with self.assertRaises(ValidationError):
            wizard.action_assign()
        wizard.confirm_replace = True
        wizard.action_assign()
        self.assertEqual(self.p.gt_storefront_brand_id, self.brand)

    def test_22_atomic(self):
        wizard = self.wizard(self.p | self.global_p, self.brand)
        with self.assertRaises(ValidationError):
            wizard.action_assign()
        self.assertFalse(self.p.gt_storefront_brand_id)
