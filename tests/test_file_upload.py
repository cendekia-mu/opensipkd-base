import json
import re
import shutil
import subprocess
import unittest

import colander
import deform
from deform import widget

import opensipkd.base


class FileUploadTests(unittest.TestCase):
    def make_form(self, value=None):
        schema = colander.SchemaNode(
            colander.Mapping(),
            colander.SchemaNode(
                deform.FileData(),
                name="attachment",
                oid="attachment",
                missing=colander.drop,
                widget=widget.FileUploadWidget({}, size=100, accept=".pdf,.png"),
            ),
        )
        form = deform.Form(schema)
        form.set_appstruct({} if value is None else {"attachment": value})
        return form

    def test_empty_and_existing_files_render_in_both_modes(self):
        empty = self.make_form()
        editable = empty["attachment"].render()
        self.assertIn("form-control", editable)
        self.assertIn('accept=".pdf,.png"', editable)
        self.assertNotIn('id="preview-attachment"', editable)
        self.assertNotIn('id="a-preview-attachment"', empty["attachment"].render(readonly=True))

        for filename, tag in (("doc.pdf", "embed"), ("clip.mp4", "video"), ("photo.png", "img")):
            with self.subTest(filename=filename):
                form = self.make_form({
                    "filename": filename, "uid": "saved", "preview_url": "/upload/" + filename,
                })
                for readonly in (False, True):
                    html = form["attachment"].render(readonly=readonly)
                    self.assertEqual(html.count("<" + tag), 1)
                    self.assertIn('href="/upload/' + filename + '"', html)
                    self.assertIn("btn-outline-secondary", html)
                    self.assertEqual('type="file"' in html, not readonly)
                    if not readonly:
                        self.assertIn('name="uid" value="saved"', html)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to exercise upload previews")
    def test_file_selection_preview_and_size_limit(self):
        html = self.make_form()["attachment"].render()
        script = re.search(r'<script type="text/javascript">(.*?)</script>', html, re.S).group(1)
        harness = r"""
const events = {}, alerts = [], revoked = [];
const input = {files: [], value: "selected", addEventListener: (name, fn) => events[name] = fn};
const container = {children: [], replaceChildren() { this.children = []; },
                   appendChild(child) { this.children.push(child); }};
const document = {
  getElementById: id => id === "attachment" ? input : container,
  createElement: tag => ({tag})
};
const window = {URL: {
  createObjectURL: file => "blob:" + file.name,
  revokeObjectURL: url => revoked.push(url)
}};
const alert = msg => alerts.push(msg);
""" + script + r"""
events.change();
input.files = [{name: "photo.png", size: 50}];
events.change();
const image = container.children[0];
input.files = [{name: "large.pdf", size: 101}];
events.change();
const afterLarge = container.children[0];
const cleared = input.value === "";
input.files = [{name: "clip.mp4", size: 50}];
events.change();
const video = container.children[0];
input.files = [{name: "doc.pdf", size: 50}];
events.change();
const pdf = container.children[0];
input.files = [{name: "other.txt", size: 50}];
events.change();
console.log(JSON.stringify({image, afterLarge, cleared, video, pdf, alerts, revoked,
                            remaining: container.children.length}));
"""
        result = subprocess.run(
            ["node", "-e", harness], check=True, capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        self.assertEqual(data["image"]["tag"], "img")
        self.assertEqual(data["afterLarge"], data["image"])
        self.assertTrue(data["cleared"])
        self.assertEqual(data["alerts"], ["File is too big!"])
        self.assertEqual(data["video"]["tag"], "video")
        self.assertTrue(data["video"]["controls"])
        self.assertEqual(data["pdf"]["tag"], "embed")
        self.assertEqual(data["remaining"], 0)
        self.assertEqual(data["revoked"], ["blob:photo.png", "blob:clip.mp4", "blob:doc.pdf"])
