import unittest
from types import SimpleNamespace

import colander

from opensipkd.base.views.base_views import BaseView


class DefaultSchema(colander.MappingSchema):
    name = colander.SchemaNode(colander.String())


class AlternateSchema(colander.MappingSchema):
    description = colander.SchemaNode(colander.String())


class ViewListTests(unittest.TestCase):
    def setUp(self):
        self.view = BaseView.__new__(BaseView)
        self.view.req = SimpleNamespace()
        self.view.home = ""
        self.view.list_route = ""
        self.view.list_url = "/items"
        self.view.list_schema = DefaultSchema
        self.view.list_buttons = ()
        self.view.bindings = {}
        self.view.new_buttons = {}
        self.view.html_buttons = {}
        self.view.action_suffix = "/grid/act"
        self.view.allow_view = True
        self.view.allow_edit = True
        self.view.allow_delete = True
        self.view.allow_post = False
        self.view.allow_unpost = False
        self.view.allow_check = False
        self.view.check_sum = False
        self.view.check_sum_field = ""
        self.view.check_field = ""
        self.view.check_value = ""
        self.view.list_paging = True
        self.view.list_info = True
        self.view.pageLength = 25
        self.view.state_save = False
        self.view.filter_columns = False
        self.view.server_side = True
        self.view.scroll_y = False
        self.view.scroll_x = False

    def test_explicit_table_options_are_not_duplicated_or_overridden(self):
        table = self.view.view_list(
            is_object=True,
            list_info=False,
            list_paging=False,
            check_sum=True,
            check_sum_field="amount",
            check_field="status",
            check_value="open",
            server_side=False,
            tableid="items",
        )["form"]

        self.assertEqual(table.list_info, "false")
        self.assertEqual(table.paging, "false")
        self.assertEqual(table.check_sum, "true")
        self.assertEqual(table.check_sum_field, '"amount"')
        self.assertEqual(table.check_field, '"status"')
        self.assertEqual(table.check_value, '"open"')
        self.assertEqual(table.server_side, "false")
        self.assertEqual(table.tableid, "items")
        html = table.render()
        self.assertIn("paging:false", html)
        self.assertIn("info: false", html)
        self.assertIn("serverSide: false", html)

    def test_paging_and_info_default_when_unspecified_or_none(self):
        for options in ({}, {"list_paging": None, "list_info": None}):
            with self.subTest(options=options):
                table = self.view.view_list(is_object=True, **options)["form"]
                self.assertEqual(table.paging, "true")
                self.assertEqual(table.list_info, "true")

    def test_list_schema_override_is_used(self):
        table = self.view.view_list(is_object=True, list_schema=AlternateSchema)["form"]

        self.assertEqual([field.name for field in table], ["description"])

    def test_page_length_uses_view_default_and_per_call_override(self):
        self.view.pageLength = 50
        table = self.view.view_list(is_object=True)["form"]
        self.assertIn("pageLength: 50", table.render())

        table = self.view.view_list(is_object=True, pageLength=10)["form"]
        self.assertIn("pageLength: 10", table.render())
        self.assertEqual(self.view.pageLength, 50)
