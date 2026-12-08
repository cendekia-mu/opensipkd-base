from sqlalchemy import CheckConstraint, Column, SmallInteger
from sqlalchemy.orm import validates

from . import TABLE_ARGS, Base, NamaModel


class Rekening(Base, NamaModel):
    __tablename__ = 'rekening'
    __table_args__ = (
        CheckConstraint('defsign in (1, -1)', name='rekening_defsign_check'),
        TABLE_ARGS,
    )
    defsign = Column(SmallInteger, nullable=False, default=1)

    @validates('defsign')
    def validate_defsign(self, key, value):
        if value not in (1, -1):
            raise ValueError('defsign hanya boleh 1 atau -1')
        return value
