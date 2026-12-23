from odoo import Command
from odoo.exceptions import ValidationError
from .common import StorefrontCase


class TestAssignment(StorefrontCase):
    def test_selection_only(self):
        wizard = self.wizard(self.p, self.brand)
        for cmd in (Command.update(self.p.id, {'name': 'Changed'}), Command.delete(self.p.id),
                    Command.create({'name': 'Unexpected'})):
            with self.assertRaises(ValidationError):
                wizard.write({'product_ids': [cmd]})
            with self.assertRaises(ValidationError):
                self.Wizard.with_context(default_product_ids=[cmd]).create({'brand_id': self.brand.id})
        for ids in ('1', [False], [-1], [2**40]):
            with self.assertRaises(ValidationError):
                self.Wizard.with_context(active_model='product.template', active_ids=ids).default_get(['product_ids'])
        self.assertEqual(self.p.name, 'Trail Pack')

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
