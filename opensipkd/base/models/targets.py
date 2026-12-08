from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Sequence,
    SmallInteger,
    UniqueConstraint,
    func,
)

from sqlalchemy.orm import relationship

from . import TABLE_ARGS, Base, DBSession, DefaultModel, NamaModel, Rekening

MONTHS = [str(i).rjust(2, '0') for i in range(1, 13)]


class Targets(DefaultModel,Base):
    __tablename__ = 'targets'
    __table_args__ = (
        UniqueConstraint('rekening_id', 'tahun', 'typ',
                         name='target_rekening_id_tahun_typ_key'),
        TABLE_ARGS,
    )
    id = Column(Integer, Sequence('target_id_seq', schema=TABLE_ARGS['schema']),
                primary_key=True)
    rekening_id = Column(Integer, ForeignKey(f"{TABLE_ARGS['schema']}.rekening.id"))
    rekening = relationship(Rekening)
    tahun = Column(Integer)
    typ = Column(Integer)
    amt_01 = Column(Numeric)
    amt_02 = Column(Numeric)
    amt_03 = Column(Numeric)
    amt_04 = Column(Numeric)
    amt_05 = Column(Numeric)
    amt_06 = Column(Numeric)
    amt_07 = Column(Numeric)
    amt_08 = Column(Numeric)
    amt_09 = Column(Numeric)
    amt_10 = Column(Numeric)
    amt_11 = Column(Numeric)
    amt_12 = Column(Numeric)
    create_date = Column(DateTime)
    create_uid = Column(Integer)
    write_date = Column(DateTime)
    write_uid = Column(Integer)
    # typ = Column(SmallInteger)

    @classmethod
    def query_typ_sum(cls, tahun, typ):
        """Sum of monthly targets, labelled m01..m12 for existing callers."""
        months = [func.sum(getattr(cls, f'amt_{m}')).label(f'm{m}') for m in MONTHS]
        return DBSession.query(cls.tahun, cls.typ, *months). \
            group_by(cls.tahun, cls.typ). \
            filter(cls.tahun == tahun, cls.typ == typ)


TYP_VALUES = {
    1: 'Murni',
    2: 'Perubahan',
    3: 'Realisasi',
}