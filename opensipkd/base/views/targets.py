import colander
from deform import widget
from sqlalchemy import case

from opensipkd.base.models import Rekening, Targets
from opensipkd.base.models.targets import TYP_VALUES
from opensipkd.base.views import base_views


@colander.deferred
def typ_widget(node, kw):
    return widget.SelectWidget(values=list(TYP_VALUES.items()))


@colander.deferred
def rekening_widget(node, kw):
    rows = Rekening.query().order_by(Rekening.kode).all()
    values = [(r.id, f"{r.kode} - {r.nama}") for r in rows]
    return widget.Select2Widget(values=values, placeholder="Pilih Rekening")


class ListSchema(colander.Schema):
    id = colander.SchemaNode(colander.String(), title="Action")
    tahun = colander.SchemaNode(colander.Integer())
    rekening_id = colander.SchemaNode(
        colander.String(), title="Rekening", field=Rekening.nama)
    typ = colander.SchemaNode(
        colander.String(), title="Tipe",
        field=case(TYP_VALUES, value=Targets.typ, else_=''))
    amt_03 = colander.SchemaNode(colander.Decimal(), title="Maret")
    amt_06 = colander.SchemaNode(colander.Decimal(), title="Juni")
    amt_09 = colander.SchemaNode(colander.Decimal(), title="September")
    amt_12 = colander.SchemaNode(colander.Decimal(), title="Desember")
    # jenis = colander.SchemaNode(colander.Integer())


class AddSchema(colander.Schema):
    tahun = colander.SchemaNode(colander.Integer(), oid="tahun")
    rekening_id = colander.SchemaNode(
        colander.Integer(), title="Rekening", missing=None, oid="rekening_id",
        widget=rekening_widget)
    typ = colander.SchemaNode(
        colander.Integer(), title="Tipe", missing=None, oid="typ",
        widget=typ_widget)
    # jenis = colander.SchemaNode(
    #     colander.Integer(), missing=None, oid="jenis")
    amt_01 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Januari", oid="amt_01")
    amt_02 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Februari", oid="amt_02")
    amt_03 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Maret", oid="amt_03")
    amt_04 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="April", oid="amt_04")
    amt_05 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Mei", oid="amt_05")
    amt_06 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Juni", oid="amt_06")
    amt_07 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Juli", oid="amt_07")
    amt_08 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Agustus", oid="amt_08")
    amt_09 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="September", oid="amt_09")
    amt_10 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Oktober", oid="amt_10")
    amt_11 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="November", oid="amt_11")
    amt_12 = colander.SchemaNode(
        colander.Decimal(), missing=None, title="Desember", oid="amt_12")


class EditSchema(AddSchema):
    id = colander.SchemaNode(colander.String(),
                             missing=colander.drop,
                             widget=widget.HiddenWidget())


class Views(base_views.BaseView):
    def __init__(self, request):
        super().__init__(request)
        self.list_route = 'base-targets'
        self.table = Targets
        self.list_schema = ListSchema
        self.add_schema = AddSchema
        self.edit_schema = EditSchema

    def list_join(self, query, **kwargs):
        return query.outerjoin(Rekening, Rekening.id == Targets.rekening_id)
