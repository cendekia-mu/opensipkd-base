import unittest
from html.parser import HTMLParser

import colander
import deform
from deform import widget

import opensipkd.base
from opensipkd.base.widgets.widget_os import TextInputWidget


class ItemClasses(HTMLParser):
    def __init__(self):
        super().__init__()
        self.classes = {}
        self.form_classes = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "div" and attributes.get("id", "").startswith("item-"):
            self.classes[attributes["id"]] = attributes.get("class", "").split()
        if tag == "form":
            self.form_classes = attributes.get("class", "").split()


class MappingItemTests(unittest.TestCase):
    def test_default_rows_are_inline_and_custom_item_classes_are_preserved(self):
        schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(colander.String(), name="name"),
            colander.SchemaNode(colander.String(), name="code", widget=TextInputWidget()),
            colander.SchemaNode(
                colander.String(),
                name="custom",
                widget=widget.TextInputWidget(item_css_class="custom-row"),
            ),
            colander.SchemaNode(
                colander.String(), name="hidden", widget=widget.HiddenWidget()
            ),
        )
        form = deform.Form(schema)
        parsed = ItemClasses()
        parsed.feed(form.render())

        for field in (form["name"], form["code"]):
            classes = parsed.classes["item-" + field.oid]
            self.assertIn("inline-form-row", classes)
            self.assertIn(field.default_item_css_class(), classes)

        custom = parsed.classes["item-" + form["custom"].oid]
        self.assertIn("custom-row", custom)
        self.assertNotIn("inline-form-row", custom)
        self.assertNotIn("item-" + form["hidden"].oid, parsed.classes)

    def test_readonly_form_has_global_style_class_without_losing_custom_class(self):
        schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(colander.String(), name="name"),
        )
        form = deform.Form(schema, css_class="custom-form")
        readonly = ItemClasses()
        readonly.feed(form.render(readonly=True))
        editable = ItemClasses()
        editable.feed(form.render())

        self.assertIn("custom-form", readonly.form_classes)
        self.assertIn("deform-readonly-form", readonly.form_classes)
        self.assertNotIn("deform-readonly-form", editable.form_classes)


if __name__ == "__main__":
    unittest.main()
