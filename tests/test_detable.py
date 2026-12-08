import json
import shutil
import subprocess
import unittest

import colander

from opensipkd.detable import Button, DeTable


class DeTableTests(unittest.TestCase):
    def setUp(self):
        self.schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(colander.String(), name="id"),
            colander.SchemaNode(colander.String(), name="name"),
        )

    def test_delete_button_uses_the_selected_mode(self):
        for allow_check in (False, True):
            with self.subTest(allow_check=allow_check):
                table = DeTable(
                    self.schema, "/items", buttons=("delete",), allow_check=allow_check
                )
                self.assertEqual("mdetableCheckList" in table.scripts, allow_check)
                self.assertEqual("'/delete?'" in table.scripts, not allow_check)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to exercise the action renderer")
    def test_action_renderer_defaults_and_overrides(self):
        cases = (
            ({}, ("/view",)),
            ({"allow_view": False}, ()),
            ({"allow_edit": True, "allow_delete": True,
              "allow_post": True, "allow_unpost": True},
             ("/view", "/edit", "/delete", "/post", "/unpost")),
            ({"allow_check": True}, ("checkbox",)),
        )
        for options, expected in cases:
            with self.subTest(options=options):
                html = DeTable(self.schema, "/items", **options).render()
                renderer = html.split(
                    'detableColumns[co].render = function (id, typ, data, setting) {',
                    1,
                )[1].split("}else if(detableColumns[co].data==check_field)", 1)[0]
                script = (
                    'let detableColumns = [{data: "id"}], co = 0, mtableId = "detable";'
                    'detableColumns[co].render = function (id, typ, data, setting) {'
                    + renderer +
                    'console.log(detableColumns[co].render("42", "display", {id: "42"}));'
                )
                result = subprocess.run(
                    ["node", "-e", script], check=True, capture_output=True, text=True
                ).stdout
                for action in ("/view", "/edit", "/delete", "/post", "/unpost", "checkbox"):
                    self.assertEqual(action in result, action in expected, action)

    def test_post_and_unpost_actions_follow_their_own_flags(self):
        for allow_post in (False, True):
            for allow_unpost in (False, True):
                with self.subTest(allow_post=allow_post, allow_unpost=allow_unpost):
                    table = DeTable(
                        self.schema,
                        "/items",
                        allow_view=False,
                        allow_edit=False,
                        allow_delete=False,
                        allow_post=allow_post,
                        allow_unpost=allow_unpost,
                    )
                    action_expression = table.action_url(None)
                    html = table.render()
                    self.assertEqual("/post" in action_expression, allow_post)
                    self.assertEqual("/unpost" in action_expression, allow_unpost)
                    self.assertEqual('/post">' in html, allow_post)
                    self.assertEqual('/unpost">' in html, allow_unpost)
                    for action in ("/view", "/edit", "/delete"):
                        self.assertNotIn(action, action_expression)
                    if not allow_post and not allow_unpost:
                        self.assertEqual(action_expression, "''")

    def test_button_preserves_explicit_oid(self):
        self.assertEqual(Button("edit", oid="custom").oid, "custom")

    def test_string_columns_are_left_aligned_without_overriding_explicit_alignment(self):
        schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(colander.String(), name="code"),
            colander.SchemaNode(colander.String(), name="other_code"),
            colander.SchemaNode(colander.String(), name="right", aligned="dt-right"),
            colander.SchemaNode(colander.String(), name="formatted", thousand={"precision": 2}),
            colander.SchemaNode(colander.Integer(), name="amount"),
            colander.SchemaNode(colander.Integer(), name="left_amount", aligned="dt-left"),
        )
        table = DeTable(schema, "/items")
        columns = {column.name: table._column_config(column) for column in schema}

        self.assertIn("dt-left", columns["code"]["className"].split())
        self.assertIn("dt-left", columns["other_code"]["className"].split())
        self.assertEqual("dt-right", columns["right"]["className"])
        self.assertEqual("dt-left", columns["formatted"]["className"])
        self.assertEqual("text-right", columns["amount"]["className"])
        self.assertIn("dt-left", columns["left_amount"]["className"].split())
        self.assertIn('"className": "dt-left"', table.columns)

    def test_page_length_defaults_and_custom_values(self):
        for value, menu in (
            (25, "[[10, 25, 50, 100], [10, 25, 50, 100]]"),
            (15, "[[10, 15, 25, 50, 100], [10, 15, 25, 50, 100]]"),
            (-1, '[[10, 25, 50, 100, -1], [10, 25, 50, 100, "Semua"]]'),
        ):
            with self.subTest(pageLength=value):
                table = DeTable(self.schema, "/items", pageLength=value)
                html = table.render()
                self.assertIn(f"pageLength: {value}", html)
                self.assertIn(f"lengthMenu: {menu}", html)

        self.assertIn("pageLength: 25", DeTable(self.schema, "/items").render())

    def test_page_length_rejects_invalid_values(self):
        for value in (0, -2, True, 2.5, "25", None):
            with self.subTest(pageLength=value):
                with self.assertRaises((TypeError, ValueError)):
                    DeTable(self.schema, "/items", pageLength=value)

    def test_client_data_and_builtin_scripts_render_without_jquery(self):
        schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(colander.String(), name="id"),
            colander.SchemaNode(colander.Integer(), name="amount"),
            colander.SchemaNode(colander.Boolean(), name="active"),
        )
        data = [{"id": "</script>", "amount": 1234, "active": True},
                {"id": "2", "amount": None, "active": False}]
        html = DeTable(
            schema, "/items", server_side=False, data=data,
            buttons=("csv", "csv2", "xls"),
        ).render()
        json_data = html.split("if (!false) param_data = ", 1)[1].split(";", 1)[0]
        self.assertEqual(data, json.loads(json_data))
        self.assertNotIn("</script>", json_data)
        self.assertIn("DataTable.render.number(", html)
        self.assertNotIn("$.param", html)
        self.assertNotIn("$(", html)
        self.assertNotIn("deform.addCallback", html)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to exercise the JavaScript serializer")
    def test_export_serializer_preserves_nested_datatables_parameters(self):
        html = DeTable(self.schema, "/items", buttons=("csv",)).render()
        serializer = html.split("function serializeTableParams(params) {", 1)[1].split(
            "let tb_array", 1
        )[0]
        script = (
            "function serializeTableParams(params) {" + serializer +
            'console.log(serializeTableParams({columns:[{data:"a b",search:'
            '{value:"x&y",regex:false}},{data:null}],order:[{column:1,dir:"asc"}],'
            'extra:[1,null,"a b"]}));'
        )
        result = subprocess.run(
            ["node", "-e", script], check=True, capture_output=True, text=True
        )
        self.assertEqual(
            "columns%5B0%5D%5Bdata%5D=a%20b&"
            "columns%5B0%5D%5Bsearch%5D%5Bvalue%5D=x%26y&"
            "columns%5B0%5D%5Bsearch%5D%5Bregex%5D=false&"
            "columns%5B1%5D%5Bdata%5D=&"
            "order%5B0%5D%5Bcolumn%5D=1&order%5B0%5D%5Bdir%5D=asc&"
            "extra%5B%5D=1&extra%5B%5D=&extra%5B%5D=a%20b",
            result.stdout.strip(),
        )
