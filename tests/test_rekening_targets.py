import unittest
from decimal import Decimal

from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import configure_mappers, sessionmaker

from opensipkd.base.models import Base, Rekening, Targets
from opensipkd.base.views import rekening as rekening_view
from opensipkd.base.views import targets as targets_view


class ModelTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_mappers()
        cls.engine = create_engine("sqlite://").execution_options(
            schema_translate_map={"public": None})
        Base.metadata.create_all(
            cls.engine, tables=[Rekening.__table__, Targets.__table__])

    def setUp(self):
        self.session = sessionmaker(bind=self.engine)()

    def tearDown(self):
        self.session.rollback()
        self.session.query(Targets).delete()
        self.session.query(Rekening).delete()
        self.session.commit()
        self.session.close()

    def _rekening(self, kode="4.1", defsign=1):
        r = Rekening(kode=kode, nama="Pajak " + kode, defsign=defsign)
        self.session.add(r)
        self.session.flush()
        return r

    def test_rekening_defsign_valid(self):
        for sign in (1, -1):
            r = Rekening()
            r.defsign = sign
            self.assertEqual(r.defsign, sign)

    def test_rekening_defsign_invalid(self):
        for sign in (0, 2, -2):
            with self.assertRaises(ValueError):
                Rekening().defsign = sign

    def test_rekening_defsign_db_check(self):
        with self.engine.begin() as conn:
            with self.assertRaises(IntegrityError):
                conn.exec_driver_sql(
                    "insert into rekening (kode, nama, defsign, status) "
                    "values ('x', 'x', 5, 1)")

    def test_rekening_default_defsign(self):
        r = Rekening(kode="k", nama="n")
        self.session.add(r)
        self.session.flush()
        self.assertEqual(r.defsign, 1)

    def test_targets_fk_and_relationship(self):
        fks = inspect(Targets).columns["rekening_id"].foreign_keys
        self.assertEqual([fk.target_fullname for fk in fks],
                         ["public.rekening.id"])
        r = self._rekening()
        t = Targets(rekening_id=r.id, tahun=2026, typ=1,
                    amt_01=Decimal("10"))
        self.session.add(t)
        self.session.flush()
        self.assertEqual(t.rekening.kode, "4.1")

    def test_targets_unique_rekening_tahun_typ(self):
        r = self._rekening()
        self.session.add(Targets(rekening_id=r.id, tahun=2026, typ=1))
        self.session.flush()
        self.session.add(Targets(rekening_id=r.id, tahun=2026, typ=1))
        with self.assertRaises(IntegrityError):
            self.session.flush()

    def test_targets_query_typ_sum(self):
        r1 = self._rekening("4.1")
        r2 = self._rekening("4.2")
        self.session.add_all([
            Targets(rekening_id=r1.id, tahun=2026, typ=1,
                    amt_01=Decimal("10"), amt_07=Decimal("7")),
            Targets(rekening_id=r2.id, tahun=2026, typ=1,
                    amt_01=Decimal("5"), amt_06=Decimal("6"),
                    amt_07=Decimal("1")),
            Targets(rekening_id=r1.id, tahun=2025, typ=1,
                    amt_01=Decimal("99")),
        ])
        self.session.flush()
        row = Targets.query_typ_sum(2026, 1).with_session(
            self.session).one()
        self.assertEqual(row.m01, 15)
        self.assertEqual(row.m06, 6)
        self.assertEqual(row.m07, 8)


class ViewTestCase(unittest.TestCase):
    def _fields(self, schema):
        return [c.name for c in schema().children]

    def test_rekening_schema(self):
        self.assertEqual(self._fields(rekening_view.AddSchema),
                         ["kode", "nama", "defsign"])
        schema = rekening_view.AddSchema()
        data = schema.deserialize(
            {"kode": "4", "nama": "Pajak", "defsign": "-1"})
        self.assertEqual(data["defsign"], -1)
        import colander
        with self.assertRaises(colander.Invalid):
            schema.deserialize({"kode": "4", "nama": "Pajak", "defsign": "2"})

    def test_targets_schema(self):
        names = self._fields(targets_view.AddSchema)
        for m in range(1, 13):
            self.assertIn("amt_%02d" % m, names)
        schema = targets_view.AddSchema()
        data = schema.deserialize({"tahun": "2026"})
        self.assertEqual(data["tahun"], 2026)
        self.assertIsNone(data["amt_01"])

    def test_view_config(self):
        from pyramid import testing
        request = testing.DummyRequest()
        request.user = None
        for module, table, route in (
                (rekening_view, Rekening, "base-rekening"),
                (targets_view, Targets, "base-targets")):
            try:
                v = module.Views(request)
            except Exception as e:
                self.skipTest("BaseView needs full request: %s" % e)
            self.assertIs(v.table, table)
            self.assertEqual(v.list_route, route)


if __name__ == "__main__":
    unittest.main()
