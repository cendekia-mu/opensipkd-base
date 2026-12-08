import colander
from deform import widget

from opensipkd.base.models import Rekening
from opensipkd.base.views import base_views

DEFSIGN_VALUES = ((1, "1 (Debet)"), (-1, "-1 (Kredit)"))


class ListSchema(colander.Schema):
    id = colander.SchemaNode(colander.String(), title="Action")
    kode = colander.SchemaNode(colander.String())
    nama = colander.SchemaNode(colander.String())
    defsign = colander.SchemaNode(colander.Integer(), title="Def Sign")


class AddSchema(colander.Schema):
    kode = colander.SchemaNode(
        colander.String(),
        validator=colander.Length(max=32),
        oid="kode")
    nama = colander.SchemaNode(
        colander.String(),
        validator=colander.Length(max=128),
        oid="nama")
    defsign = colander.SchemaNode(
        colander.Integer(),
        title="Def Sign",
        validator=colander.OneOf([1, -1]),
        widget=widget.SelectWidget(values=DEFSIGN_VALUES),
        default=1,
        oid="defsign")


class EditSchema(AddSchema):
    id = colander.SchemaNode(colander.String(),
                             missing=colander.drop,
                             widget=widget.HiddenWidget())


class Views(base_views.BaseView):
    def __init__(self, request):
        super().__init__(request)
        self.list_route = 'base-rekening'
        self.table = Rekening
        self.list_schema = ListSchema
        self.add_schema = AddSchema
        self.edit_schema = EditSchema
